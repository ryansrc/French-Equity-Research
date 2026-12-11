"""ESEF / XBRL / iXBRL financial-fact collector.

Extracts tagged facts from ESEF annual-report instances using Arelle
(https://arelle.org), the open-source XBRL processor. No commercial API, no
AI: facts are taken verbatim from the instance; missing values stay None.

Entry points:
* ``collect(urls=[...], company_isin=...)`` — ingest given instance URLs for a
  company (CLI-driven),
* ``collect()`` with no arguments — discover unprocessed XBRL/iXBRL documents
  already archived in the raw volume and extract their facts.

For each instance:
1. raw bytes are archived (SHA256) like any source document,
2. Arelle loads the instance and emits one row per fact:
   concept, value, unit, period, dimensions, entity identifier,
3. facts are attached to an existing FinancialPeriod (created if new) and
   inserted as FinancialFact rows (deduped by the unique constraint).

The entity identifier in the instance must match the company's ISIN; otherwise
facts are skipped and a warning is logged — facts are never attributed to the
wrong company.
"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import select, insert
from sqlalchemy.orm import selectinload

from app.collectors.base import (
    BaseCollector,
    CollectionResult,
    SourceUnavailable,
    fetch_with_retry,
)
from app.models import Company, Document, FinancialFact, FinancialPeriod

logger = logging.getLogger("fer.collectors.esef")

XBRL_FORMATS = {"xbrl", "ixbrl", "xhtml", "html", "xml"}

ISO4217_NS = "http://www.iso.org/iso/4217"


def _slug(text: str | None, fallback: str = "document", max_len: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")
    return s[:max_len] or fallback


def _to_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError, TypeError):
        return None


def _qname_local(qname: Any) -> str | None:
    if qname is None:
        return None
    text = str(qname)
    if ":" in text:
        return text.split(":", 1)[1]
    return text


def document_format_from_url(url: str) -> str | None:
    path = urlparse(url).path.lower()
    for ext, fmt in (
        (".xbrl", "xbrl"),
        (".ixbrl", "ixbrl"),
        (".xhtml", "xhtml"),
        (".html", "xhtml"),
        (".xml", "xml"),
    ):
        if path.endswith(ext):
            return fmt
    return None


def _unit_currency_and_unit(unit: Any) -> tuple[str | None, str | None]:
    """Return (currency, unit) from an Arelle unit object.

    Single ISO-4217 measure -> currency = measure (e.g. EUR), unit = None.
    xbrli:shares -> unit = 'shares'.
    Divide / other -> unit = joined measure names, currency from ISO measure
    if present.
    """
    if unit is None:
        return None, None
    measures = []
    for numerator, _denominator in getattr(unit, "measures", []) or []:
        measures.extend(numerator)
    currency = None
    names = []
    for m in measures:
        ns = getattr(m, "namespaceURI", None) or ""
        local = _qname_local(m)
        names.append(local or str(m))
        if ns == ISO4217_NS and local:
            currency = local
    if not names:
        return currency, None
    unit_text = " / ".join(names) if len(names) > 1 else names[0]
    return currency, unit_text[:40]


class ExtractedFact:
    __slots__ = (
        "concept",
        "value",
        "unit",
        "currency",
        "context_id",
        "period_type",
        "period_start",
        "period_end",
        "dimensions",
        "entity_identifier",
    )

    def __init__(self, **kwargs: Any) -> None:
        for k, v in kwargs.items():
            setattr(self, k, v)


def _extract_with_arelle(file_path: str) -> tuple[str | None, list[ExtractedFact]]:
    """Blocking: load an instance with Arelle and return (entity, facts).

    Runs in a worker thread from the collector (Arelle is synchronous and
    CPU-bound).
    """
    import logging as _logging

    _logging.disable(_logging.CRITICAL)  # quiet Arelle's verbose logging

    from arelle.Cntlr import Cntlr
    from arelle.ModelManager import ModelManager

    cntlr = Cntlr()
    model_manager = ModelManager(cntlr)
    model_xbrl = model_manager.load(file_path)

    entity_identifier: str | None = None
    facts: list[ExtractedFact] = []
    for fact in model_xbrl.facts:
        # iXBRL facts carry their concept in the `name` attribute (e.g.
        # ifrs:Revenue); wrapper elements (ix:nonFraction) have no name.
        concept = fact.attrib.get("name")
        if not concept:
            continue
        value = _to_decimal(fact.value)
        if value is None:
            # text block or unparseable number: not a storable numeric fact
            continue

        ctx = fact.context
        period_type = "duration"
        period_start: date | None = None
        period_end: date | None = None
        if ctx is not None:
            if ctx.isInstantPeriod:
                period_type = "instant"
                instant = ctx.instantDate
                period_end = instant.date() if isinstance(instant, datetime) else instant
            elif ctx.isStartEndPeriod:
                period_type = "duration"
                if ctx.startDatetime:
                    period_start = ctx.startDatetime.date()
                if ctx.endDatetime:
                    period_end = ctx.endDatetime.date()
            if entity_identifier is None:
                entity_identifier = ctx.entityIdentifier

        currency, unit_text = _unit_currency_and_unit(fact.unit)

        dimensions: dict[str, str] = {}
        if ctx is not None:
            for dv in list(getattr(ctx, "segDimValues", []) or []) + list(
                getattr(ctx, "scenDimValues", []) or []
            ):
                aspect = _qname_local(getattr(dv, "qname", None))
                member = _qname_local(getattr(dv, "memberQname", None))
                if aspect and member:
                    dimensions[aspect] = member

        facts.append(
            ExtractedFact(
                concept=concept,
                value=value,
                unit=unit_text,
                currency=currency,
                context_id=fact.contextID,
                period_type=period_type,
                period_start=period_start,
                period_end=period_end,
                dimensions=dimensions or None,
                entity_identifier=entity_identifier,
            )
        )

    logger.info("Arelle extracted %s facts from %s", len(facts), file_path)
    return entity_identifier, facts


class EsefCollector(BaseCollector):
    source = "esef"
    base_url = None  # ESEF instances live on issuers' own sites

    def __init__(self, session, raw_dir=None) -> None:
        super().__init__(session, raw_dir)

    # ------------------------------------------------------------------ #
    # document discovery / resolution
    # ------------------------------------------------------------------ #
    async def _discover_documents(self) -> list[Document]:
        stmt = (
            select(Document)
            .options(selectinload(Document.company))
            .where(Document.file_format.in_(XBRL_FORMATS))
            .order_by(Document.collected_at.desc())
            .limit(50)
        )
        rows = (await self.session.execute(stmt)).scalars().all()
        out: list[Document] = []
        for doc in rows:
            meta = doc.meta or {}
            if meta.get("esef_extracted"):
                continue
            out.append(doc)
        return out

    async def _document_bytes(self, document: Document) -> bytes:
        if document.raw_path and Path(document.raw_path).exists():
            return await asyncio.to_thread(Path(document.raw_path).read_bytes)
        if not document.document_url:
            raise SourceUnavailable(f"document {document.id} has no archived file or URL")
        resp = await fetch_with_retry(self.client, "GET", document.document_url)
        if resp.status_code >= 400:
            raise SourceUnavailable(f"HTTP {resp.status_code} fetching {document.document_url}")
        return resp.content

    # ------------------------------------------------------------------ #
    # period / fact upserts
    # ------------------------------------------------------------------ #
    async def _get_or_create_period(self, company: Company, ef: ExtractedFact) -> FinancialPeriod:
        stmt = select(FinancialPeriod).where(
            FinancialPeriod.company_id == company.id,
            FinancialPeriod.period_type == ef.period_type,
            FinancialPeriod.period_start == ef.period_start,
            FinancialPeriod.period_end == ef.period_end,
            FinancialPeriod.is_consolidated.is_(True),
        )
        period = (await self.session.execute(stmt)).scalar_one_or_none()
        if period is None:
            period_end = ef.period_end or ef.period_start
            period_start = ef.period_start
            period = FinancialPeriod(
                company_id=company.id,
                period_type=ef.period_type,
                period_start=period_start,
                period_end=period_end,
                fiscal_year=period_end.year if period_end else None,
                is_consolidated=True,
                currency=ef.currency or "EUR",
                period_label=(
                    f"{period_start} to {period_end}"
                    if period_start and period_end
                    else str(period_end)
                ),
            )
            self.session.add(period)
            await self.session.flush()
        return period

    async def _upsert_facts(
        self, company: Company, document: Document, facts: list[ExtractedFact]
    ) -> tuple[int, int]:
        inserted = 0
        for ef in facts:
            period = await self._get_or_create_period(company, ef)
            stmt = insert(FinancialFact).values(
                company_id=company.id,
                period_id=period.id,
                document_id=document.id,
                concept=ef.concept,
                value=ef.value,
                unit=ef.unit,
                currency=ef.currency or "EUR",
                context=ef.context_id,
                dimensions=ef.dimensions,
                fiscal_year=(
                    (ef.period_end or ef.period_start).year
                    if ef.period_end or ef.period_start
                    else None
                ),
                period_type=ef.period_type,
            )
            stmt = stmt.on_conflict_do_nothing(
                index_elements=[
                    FinancialFact.company_id,
                    FinancialFact.period_id,
                    FinancialFact.document_id,
                    FinancialFact.concept,
                ]
            )
            res = await self.session.execute(stmt)
            inserted += res.rowcount or 0
        return inserted, len(facts)

    # ------------------------------------------------------------------ #
    # per-instance processing
    # ------------------------------------------------------------------ #
    async def _ingest_one(self, url: str, company: Company) -> tuple[bool, str]:
        """Return (ok, message) for a single instance URL."""
        # Reuse an existing Document row for this URL (whatever source archived
        # it first) so we never archive or extract the same bytes twice.
        document = (
            await self.session.execute(select(Document).where(Document.document_url == url))
        ).scalar_one_or_none()
        if document is None:
            try:
                resp = await fetch_with_retry(self.client, "GET", url)
            except SourceUnavailable as exc:
                return False, str(exc)
            if resp.status_code >= 400:
                return False, f"HTTP {resp.status_code}"
            archive = self.archive_raw(resp.content, url, subdir="esef")
            document = Document(
                company_id=company.id,
                source=self.source,
                document_type=_slug(urlparse(url).path.rsplit("/", 1)[-1], fallback="esef_report"),
                title=urlparse(url).path.rsplit("/", 1)[-1] or url,
                document_url=url,
                raw_path=archive.path,
                sha256=archive.sha256,
                file_size=archive.size,
                file_format=document_format_from_url(url),
                metadata={"source_url": url},
            )
            self.session.add(document)
            await self.session.flush()

        if document.meta and document.meta.get("esef_extracted"):
            return True, "already extracted"

        try:
            content = await self._document_bytes(document)
        except SourceUnavailable as exc:
            return False, str(exc)
        # ensure the archived copy exists for Arelle to read from disk
        if not document.raw_path or not Path(document.raw_path).exists():
            archive = self.archive_raw(content, document.document_url or url, subdir="esef")
            document.raw_path = archive.path
            document.sha256 = archive.sha256
            document.file_size = archive.size
            document.file_format = document.file_format or document_format_from_url(
                document.document_url or url
            )
            await self.session.flush()

        try:
            entity_identifier, facts = await asyncio.to_thread(
                _extract_with_arelle, str(Path(document.raw_path))
            )
        except Exception as exc:  # Arelle failure on this instance
            logger.exception("Arelle extraction failed for %s: %s", document.raw_path, exc)
            return False, f"arelle: {exc!r}"

        if company.isin and entity_identifier and company.isin not in str(entity_identifier):
            logger.warning(
                "ESEF entity %s does not match company ISIN %s; skipping facts",
                entity_identifier,
                company.isin,
            )
            return False, "entity/company mismatch"

        inserted, total = await self._upsert_facts(company, document, facts)
        meta = dict(document.meta or {})
        meta.update(
            {
                "esef_extracted": True,
                "esef_entity": entity_identifier,
                "esef_fact_count": inserted,
                "esef_facts_seen": total,
                "esef_extracted_at": datetime.now(tz=timezone.utc).isoformat(),
            }
        )
        document.meta = meta
        await self.session.flush()
        return True, f"{inserted}/{total} facts inserted"

    # ------------------------------------------------------------------ #
    # main entry
    # ------------------------------------------------------------------ #
    async def collect(
        self, urls: list[str] | None = None, company_isin: str | None = None
    ) -> CollectionResult:
        result = CollectionResult(source=self.source)
        company: Company | None = None
        if company_isin:
            company = await self.resolve_company_by_isin(company_isin)
            if company is None:
                result.status = "failed"
                result.error_message = f"company with ISIN {company_isin} not in referential"
                return result

        async with self:
            await self._upsert_datasource(
                description="ESEF XBRL/iXBRL annual-report instances",
                reliability="unverified",
            )
            if urls is None:
                documents = await self._discover_documents()
            else:
                if company is None:
                    result.status = "failed"
                    result.error_message = "company_isin is required when passing explicit urls"
                    return result
                documents = []

            processed = inserted = skipped = failed_items = 0
            if urls is None:
                for document in documents:
                    company = document.company
                    processed += 1
                    if company is None or not company.isin:
                        failed_items += 1
                        logger.warning(
                            "ESEF document %s has no company/ISIN, skipping", document.id
                        )
                        continue
                    ok, message = await self._ingest_one(document.document_url or "", company)
                    if ok:
                        if message == "already extracted":
                            skipped += 1
                        else:
                            inserted += 1
                    else:
                        failed_items += 1
                        logger.warning("ESEF %s: %s", document.document_url, message)
            else:
                if company is None:
                    result.status = "failed"
                    result.error_message = "company_isin is required when passing explicit urls"
                    return result
                for url in urls:
                    processed += 1
                    ok, message = await self._ingest_one(url, company)
                    if ok:
                        if message == "already extracted":
                            skipped += 1
                        else:
                            inserted += 1
                    else:
                        failed_items += 1
                        logger.warning("ESEF %s: %s", url, message)

        result.processed = processed
        result.inserted = inserted
        result.skipped = skipped
        result.failed_items = failed_items
        result.details = {
            "instances_seen": processed,
            "instances_inserted": inserted,
            "instances_skipped": skipped,
            "instances_failed": failed_items,
        }
        result.status = "partial" if failed_items else "completed"
        return result

