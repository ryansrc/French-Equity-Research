"""Import ESEF/XBRL annual reports from data.gouv.fr SocietesCotees_FR.

Pipeline per company:
  1. Download ixbrlviewer.html from filings.xbrl.org (URL from CSV column esef_lien_rapport)
  2. Extract application/x.ixbrl-viewer+json block -> filingDocuments ZIP path
  3. Download ZIP, extract .html iXBRL instance file
  4. Parse iXBRL (ix:nonFraction elements) with xml.etree.ElementTree -> FinancialFact rows
  5. Commit after each company (durable progress)
  6. Run compute_all() at the end

Run inside fer-api container:

    docker cp import_esef.py fer-api:/app/import_esef.py
    docker cp societe_cotee.csv fer-api:/app/societe_cotee.csv
    docker exec -d fer-api python /app/import_esef.py
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import re
import sys
import zipfile
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from xml.etree import ElementTree as ET

import httpx
from sqlalchemy import insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

sys.path.insert(0, "/app")

from app.database import AsyncSessionLocal  # noqa: E402
from app.financial_engine import compute_all  # noqa: E402
from app.models import Company, FinancialFact, FinancialPeriod  # noqa: E402

CSV_PATH = Path("/app/societe_cotee.csv")
LOG = logging.getLogger("import_esef")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def _to_decimal(value: str | None) -> Decimal | None:
    if value is None or value.strip() == "":
        return None
    try:
        return Decimal(value.strip().replace(" ", "").replace(",", ""))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(value.strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _parse_xbrl_file(file_path: str) -> tuple[str | None, list[dict]]:
    """Parse an XBRL instance or iXBRL HTML file.

    Returns (entity_identifier, list_of_fact_dicts).
    """
    tree = ET.parse(file_path)
    root = tree.getroot()

    # Collect all contexts
    contexts: dict[str, dict] = {}
    for ctx in root.iter():
        if _strip_ns(ctx.tag) == "context":
            ctx_id = ctx.get("id")
            if not ctx_id:
                continue
            period_type = None
            period_start = None
            period_end = None
            entity = None
            for child in ctx:
                tag = _strip_ns(child.tag)
                if tag == "period":
                    for pc in child:
                        pct = _strip_ns(pc.tag)
                        if pct == "startDate":
                            period_start = _parse_date(pc.text)
                        elif pct == "endDate":
                            period_end = _parse_date(pc.text)
                        elif pct == "instant":
                            period_end = _parse_date(pc.text)
                            period_type = "instant"
                    if period_type is None:
                        period_type = (
                            "duration" if period_start and period_end else "instant"
                        )
                elif tag == "entity":
                    for ec in child:
                        ect = _strip_ns(ec.tag)
                        if ect == "identifier":
                            entity = ec.text
            contexts[ctx_id] = {
                "id": ctx_id,
                "period_type": period_type,
                "period_start": period_start,
                "period_end": period_end,
                "entity": entity,
            }

    # Collect all units
    units: dict[str, dict] = {}
    for unit in root.iter():
        if _strip_ns(unit.tag) == "unit":
            uid = unit.get("id")
            if not uid:
                continue
            measures = []
            for measure in unit.iter():
                if _strip_ns(measure.tag) == "measure":
                    t = (measure.text or "").strip()
                    if t:
                        measures.append(t)
            currency = None
            unit_type = None
            for m in measures:
                if m.startswith("iso4217:"):
                    currency = m.split(":", 1)[1]
                elif m.startswith("xbrli:"):
                    unit_type = m.split(":", 1)[1]
                elif ":" not in m:
                    currency = m
            units[uid] = {"currency": currency, "unit_type": unit_type or "pure"}

    # Collect all facts
    facts: list[dict] = []
    entity_identifier = None
    for elem in root.iter():
        tag = _strip_ns(elem.tag)
        if tag in ("context", "unit", "schemaref", "linkbaseref", "roleref", "arcroleref"):
            continue
        context_ref = elem.get("contextRef")
        if not context_ref:
            continue
        # For iXBRL nonFraction, concept is in the 'name' attribute
        concept = elem.get("name") or tag
        value = _to_decimal(elem.text)
        if value is None:
            continue
        ctx = contexts.get(context_ref)
        if not ctx:
            continue
        if entity_identifier is None and ctx["entity"]:
            entity_identifier = ctx["entity"]
        unit_ref = elem.get("unitRef")
        unit_info = units.get(unit_ref, {})
        decimals = elem.get("decimals")
        if decimals is not None:
            try:
                decimals = int(decimals)
            except ValueError:
                decimals = None
        facts.append(
            {
                "concept": concept,
                "value": value,
                "unit": unit_info.get("unit_type"),
                "currency": unit_info.get("currency") or "EUR",
                "period_type": ctx["period_type"],
                "period_start": ctx["period_start"],
                "period_end": ctx["period_end"],
                "decimals": decimals,
                "context_id": context_ref,
            }
        )

    return entity_identifier, facts


async def _process_company(
    session,
    company: Company,
    isin: str,
    viewer_url: str,
) -> tuple[bool, str, int]:
    async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
        # Step 1: Download viewer HTML
        try:
            r = await client.get(viewer_url)
        except Exception as exc:
            return False, f"viewer download failed: {exc!r}", 0
        if r.status_code >= 400:
            return False, f"viewer HTTP {r.status_code}", 0

        # Step 2: Extract JSON block -> ZIP path
        m = re.search(
            r'<script type=["\']application/x\.ixbrl-viewer\+json["\'][^>]*>(.*?)</script>',
            r.text, re.DOTALL,
        )
        if not m:
            return False, "no ixbrl-viewer JSON block", 0
        try:
            data = json.loads(m.group(1))
        except json.JSONDecodeError:
            return False, "invalid ixbrl JSON", 0
        zip_path = data.get("filingDocuments")
        if not zip_path:
            return False, "no filingDocuments in JSON", 0

        # Step 3: Download ZIP
        zip_url = "https://filings.xbrl.org" + zip_path
        try:
            rz = await client.get(zip_url, timeout=180.0)
        except Exception as exc:
            return False, f"zip download failed: {exc!r}", 0
        if rz.status_code >= 400:
            return False, f"zip HTTP {rz.status_code}", 0

        # Step 4: Extract XBRL/iXBRL files from ZIP
        try:
            zf = zipfile.ZipFile(io.BytesIO(rz.content))
        except zipfile.BadZipFile:
            return False, "bad zip file", 0
        # Find the main instance file (.html iXBRL or .xbrl/.ixbrl instance)
        instance_files = [
            n for n in zf.namelist()
            if n.lower().endswith((".html", ".xhtml", ".ixbrl", ".xml"))
            and "catalog" not in n.lower()
            and "www." not in n  # exclude taxonomy linkbase files
        ]
        if not instance_files:
            # Fallback: try any .html file in reports/
            instance_files = [
                n for n in zf.namelist()
                if n.lower().endswith(".html")
            ]
        if not instance_files:
            return False, "no instance file in zip", 0

        # Step 5: Parse instance file(s) and insert facts
        total_facts = 0
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            for xname in instance_files:
                zf.extract(xname, tmpdir)
                fpath = Path(tmpdir) / xname
                try:
                    entity, file_facts = _parse_xbrl_file(str(fpath))
                except Exception as exc:
                    LOG.warning("  Parse error %s: %s", xname, exc)
                    continue

                # Verify entity matches company ISIN
                if company.isin and entity and company.isin not in str(entity):
                    LOG.warning(
                        "  Entity %s != ISIN %s, skipping %s",
                        entity, company.isin, xname,
                    )
                    continue

                for f in file_facts:
                    period = await _get_or_create_period(session, company, f)
                    stmt = insert(FinancialFact).values(
                        company_id=company.id,
                        period_id=period.id,
                        document_id=None,
                        concept=f["concept"],
                        value=f["value"],
                        unit=f["unit"],
                        currency=f["currency"],
                        context=f["context_id"],
                        dimensions=None,
                        fiscal_year=(
                            (f["period_end"] or f["period_start"]).year
                            if f["period_end"] or f["period_start"]
                            else None
                        ),
                        period_type=f["period_type"],
                    )
                    stmt = stmt.on_conflict_do_nothing(
                        index_elements=[
                            FinancialFact.company_id,
                            FinancialFact.period_id,
                            FinancialFact.concept,
                        ],
                    )
                    await session.execute(stmt)
                    total_facts += 1

    return True, f"{total_facts} facts", total_facts


async def _get_or_create_period(
    session, company: Company, fact: dict
) -> FinancialPeriod:
    stmt = select(FinancialPeriod).where(
        FinancialPeriod.company_id == company.id,
        FinancialPeriod.period_type == fact["period_type"],
        FinancialPeriod.period_start == fact["period_start"],
        FinancialPeriod.period_end == fact["period_end"],
        FinancialPeriod.is_consolidated.is_(True),
    )
    period = (await session.execute(stmt)).scalar_one_or_none()
    if period is None:
        period = FinancialPeriod(
            company_id=company.id,
            period_type=fact["period_type"],
            period_start=fact["period_start"],
            period_end=fact["period_end"],
            fiscal_year=(
                (fact["period_end"] or fact["period_start"]).year
                if fact["period_end"] or fact["period_start"]
                else None
            ),
            is_consolidated=True,
            currency=fact.get("currency") or "EUR",
            period_label=(
                f"{fact['period_start']} to {fact['period_end']}"
                if fact["period_start"] and fact["period_end"]
                else str(fact["period_end"] or fact["period_start"])
            ),
        )
        session.add(period)
        await session.flush()
    return period


async def main() -> None:
    isin_to_url: dict[str, str] = {}
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            isin = (row.get("isin_principal") or "").strip()
            url = (row.get("esef_lien_rapport") or "").strip()
            if isin and url:
                isin_to_url[isin] = url

    LOG.info("CSV: %s companies with ESEF URL", len(isin_to_url))

    async with AsyncSessionLocal() as session:
        done = failed = 0
        total_facts = 0

        for isin, viewer_url in isin_to_url.items():
            result = await session.execute(
                select(Company).where(Company.isin == isin)
            )
            company = result.scalar_one_or_none()
            if company is None:
                LOG.warning("ISIN %s not in referential, skipping", isin)
                failed += 1
                continue

            LOG.info("Processing %s (%s) ...", company.name, isin)
            ok, message, fact_count = await _process_company(
                session, company, isin, viewer_url
            )
            await session.commit()

            if ok:
                done += 1
                total_facts += fact_count
                LOG.info("  [%s] %s -> %s", isin, message, fact_count)
            else:
                failed += 1
                LOG.warning("  [%s] %s", isin, message)

        LOG.info(
            "Collection done: %s succeeded, %s failed, %s total facts",
            done, failed, total_facts,
        )

        LOG.info("Running financial engine...")
        computed = await compute_all(session)
        total_periods = sum(len(v) for v in computed.values())
        LOG.info(
            "Engine done: %s companies, %s period-metrics computed",
            len(computed), total_periods,
        )
        await session.commit()


if __name__ == "__main__":
    asyncio.run(main())
