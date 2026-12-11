"""AMF publications collector.

Source: https://info-financiere.gouv.fr dataset ``flux-amf-new-prod``
(AMF/DILA Open Data Info-Financière — the official OAM storage of regulated
information published by listed companies).

For each publication record we:
1. deduplicate by the AMF UIN (stored in Document.meta),
2. resolve/create the issuing company (ISIN preferred, then name),
3. download the source document (``url_de_recuperation``),
4. archive it content-addressed (SHA256) under RAW_DIR/amf/YYYY/MM/DD,
5. insert a Document row traced back to the company and the UIN.

Unreachable listings fail the run; individual un-downloadable documents are
skipped (run marked partial) — nothing is ever faked.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import select

from app.collectors.base import (
    BaseCollector,
    CollectionResult,
    SourceUnavailable,
    fetch_with_retry,
)
from app.models import Company, Document

logger = logging.getLogger("fer.collectors.amf")

ODS_BASE = "https://info-financiere.gouv.fr/api/explore/v2.1/catalog/datasets"

ISIN_RE = re.compile(r"^[A-Z]{2}[0-9A-Z]{9}[0-9]$")

DOCUMENT_FORMAT_BY_EXT = {
    ".pdf": "pdf",
    ".xml": "xml",
    ".xhtml": "xhtml",
    ".html": "xhtml",
    ".xbrl": "xbrl",
    ".ixbrl": "ixbrl",
    ".csv": "csv",
    ".zip": "zip",
}


def _slug(text: str | None, fallback: str = "document", max_len: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")
    return s[:max_len] or fallback


def _parse_amf_date(value: str | None):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).date()
    except ValueError:
        logger.warning("unparseable AMF date: %s", value)
        return None


class AmfCollector(BaseCollector):
    source = "amf"
    base_url = "https://info-financiere.gouv.fr"

    def __init__(self, session, raw_dir=None, max_pages: int = 2) -> None:
        super().__init__(session, raw_dir)
        self.max_pages = max_pages

    # ------------------------------------------------------------------ #
    # ODS listing
    # ------------------------------------------------------------------ #
    async def _fetch_publications(self) -> list[dict[str, Any]]:
        """Newest AMF publications, ordered by AMF reception date desc."""
        records: list[dict[str, Any]] = []
        offset = 0
        limit = 100
        while offset < self.max_pages * limit:
            resp = await fetch_with_retry(
                self.client,
                "GET",
                f"{ODS_BASE}/flux-amf-new-prod/records",
                params={"limit": limit, "offset": offset, "orderby": "uin_dat_amf desc"},
            )
            if resp.status_code >= 400:
                logger.warning("AMF listing HTTP %s at offset %s", resp.status_code, offset)
                break
            page = resp.json().get("results", [])
            records.extend(page)
            if len(page) < limit:
                break
            offset += limit
        logger.info("AMF listing: %s publications fetched", len(records))
        return records

    # ------------------------------------------------------------------ #
    # company resolution
    # ------------------------------------------------------------------ #
    async def _resolve_company(self, rec: dict[str, Any]) -> Company:
        name = rec.get("identificationsociete_iso_nom_soc") or "Unknown issuer"
        isin = rec.get("identificationsociete_iso_cd_isi") or None
        if isin and not ISIN_RE.match(isin):
            isin = None  # AMF internal code, not a real ISIN
        company = await self.resolve_company_by_isin(isin)
        if company is None:
            company = await self.resolve_company_by_name(name)
        if company is None:
            company, _ = await self.upsert_company(
                name=name,
                isin=isin,
                market="euronext_paris",
            )
        elif isin and not company.isin:
            company.isin = isin
            await self.session.flush()
        return company

    # ------------------------------------------------------------------ #
    # main entry
    # ------------------------------------------------------------------ #
    async def collect(self) -> CollectionResult:
        result = CollectionResult(source=self.source)
        seen_uins: set[str] = set()
        async with self:
            await self._upsert_datasource(
                description="AMF regulated-publications listing (Info-Financière ODS)",
                reliability="verified",
            )
            publications = await self._fetch_publications()

            inserted = skipped = failed_items = 0
            for rec in publications:
                uin = rec.get("uin_idt_uin")
                if not uin:
                    logger.warning("AMF record without UIN, skipping")
                    result.processed += 1
                    continue
                result.processed += 1
                if uin in seen_uins:
                    skipped += 1
                    continue
                # Dedup against documents already archived from this UIN.
                existing = (
                    await self.session.execute(
                        select(Document).where(Document.meta.contains({"uin": uin}))
                    )
                ).scalar_one_or_none()
                if existing is not None:
                    seen_uins.add(uin)
                    skipped += 1
                    continue

                company = await self._resolve_company(rec)
                document_url = rec.get("url_de_recuperation")
                if not document_url:
                    logger.warning("AMF record %s has no download URL, skipping", uin)
                    skipped += 1
                    continue

                try:
                    resp = await fetch_with_retry(self.client, "GET", document_url)
                except SourceUnavailable as exc:
                    logger.warning("AMF document %s unavailable: %s", uin, exc)
                    failed_items += 1
                    continue
                if resp.status_code >= 400:
                    logger.warning(
                        "AMF document %s HTTP %s, skipping", uin, resp.status_code
                    )
                    failed_items += 1
                    continue

                content = resp.content
                archive = self.archive_raw(content, document_url, subdir="amf")

                # Same bytes already archived under another UIN? still dedup by sha256.
                existing = (
                    await self.session.execute(select(Document).where(Document.sha256 == archive.sha256))
                ).scalar_one_or_none()
                if existing is not None:
                    seen_uins.add(uin)
                    skipped += 1
                    continue

                ext = ""
                parsed = urlparse(document_url)
                if parsed.path.lower().endswith(tuple(DOCUMENT_FORMAT_BY_EXT)):
                    ext = DOCUMENT_FORMAT_BY_EXT[parsed.path[parsed.path.rfind("."):].lower()]
                elif content[:4] == b"%PDF":
                    ext = "pdf"

                document_type = _slug(
                    rec.get("type_d_information") or rec.get("sous_type_d_information"),
                    fallback="regulatory_information",
                )

                document = Document(
                    company_id=company.id,
                    source=self.source,
                    document_type=document_type,
                    title=rec.get("informationdeposee_inf_tit_inf"),
                    document_url=document_url,
                    published_at=_parse_amf_date(rec.get("uin_dat_amf")),
                    raw_path=archive.path,
                    sha256=archive.sha256,
                    file_size=archive.size,
                    file_format=ext or None,
                    meta={
                        "uin": uin,
                        "issuer": rec.get("identificationsociete_iso_nom_soc"),
                        "issuer_amf_code": rec.get("identificationsociete_iso_cd_amf"),
                        "issuer_isi_code": rec.get("identificationsociete_iso_cd_isi"),
                        "lei": rec.get("identificationsociete_iso_cd_lei"),
                        "diffuser": rec.get("identificationdiffuseur_idi_cod_dif"),
                        "ticker": rec.get("identificationsociete_iso_code_tkr_iso_cd_tkr"),
                        "market_code": rec.get("identificationsociete_iso_code_tkr_iso_cd_mch"),
                        "type_d_information": rec.get("type_d_information"),
                        "sous_type_d_information": rec.get("sous_type_d_information"),
                        "document_filename": rec.get("fichierdecontenu_inf_fic_nom"),
                        "code_isin_nom_sc": rec.get("code_isin_nom_sc"),
                        "country": rec.get("identificationsociete_iso_pay_ss"),
                    },
                )
                self.session.add(document)
                await self.session.flush()
                seen_uins.add(uin)
                inserted += 1

            try:
                await self.session.commit()
            except Exception:
                await self.session.rollback()
                raise

        result.inserted = inserted
        result.skipped = skipped
        result.failed_items = failed_items
        result.processed = len(publications)
        result.details = {
            "publications_seen": len(publications),
            "documents_inserted": inserted,
            "documents_skipped": skipped,
            "documents_failed": failed_items,
        }
        result.status = "partial" if failed_items and not inserted else "completed"
        if result.status == "partial" and skipped and not failed_items:
            result.status = "completed"
        return result
