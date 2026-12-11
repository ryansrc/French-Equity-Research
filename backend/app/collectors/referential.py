"""Referential importer for French listed companies.

Sources (all public, no key, no AI):

* https://info-financiere.gouv.fr — AMF/DILA "Open Data Info-Financière"
  (OpenDataSoft-backed portal, official OAM storage of regulated information):
  * ``liste-code-isi`` — issuer name + AMF internal code
  * ``codes-lei`` — issuer name + LEI
  * ``flux-amf-new-prod`` — recent AMF publications; used to enrich issuer
    records with ISIN (when present) and Euronext ticker/market.

Idempotent: companies are keyed by ISIN (preferred) then name+market;
securities by ISIN, then (company, symbol). Re-runs update and never
duplicate.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

from sqlalchemy import select

from app.collectors.base import BaseCollector, CollectionResult, SourceUnavailable, fetch_with_retry
from app.models import Company, Security

logger = logging.getLogger("fer.collectors.referential")

ISIN_RE = re.compile(r"^[A-Z]{2}[0-9A-Z]{9}[0-9]$")

ODS_BASE = "https://info-financiere.gouv.fr/api/explore/v2.1/catalog/datasets"

MARKET_BY_MCH = {
    "fr": "euronext_paris",
    "nl": "euronext_amsterdam",
    "be": "euronext_brussels",
    "pt": "euronext_lisbon",
}


def _normalize_name(name: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", name.upper())


class ReferentialCollector(BaseCollector):
    source = "referential"
    base_url = "https://info-financiere.gouv.fr"

    def __init__(self, session, raw_dir=None, max_pages: int = 50) -> None:
        super().__init__(session, raw_dir)
        self.max_pages = max_pages

    # ------------------------------------------------------------------ #
    # ODS API helpers
    # ------------------------------------------------------------------ #
    async def _fetch_all_records(self, dataset: str, **params: Any) -> list[dict[str, Any]]:
        """Paginate an ODS explore v2.1 dataset (offset/limit)."""
        records: list[dict[str, Any]] = []
        offset = 0
        limit = 100
        while offset < self.max_pages * limit:
            url = f"{ODS_BASE}/{dataset}/records"
            resp = await fetch_with_retry(
                self.client, "GET", url, params={"limit": limit, "offset": offset, **params}
            )
            if resp.status_code >= 400:
                logger.warning(
                    "ODS dataset %s returned HTTP %s at offset %s", dataset, resp.status_code, offset
                )
                break
            page = resp.json().get("results", [])
            records.extend(page)
            if len(page) < limit:
                break
            offset += limit
        logger.info("ODS dataset %s: %s records fetched", dataset, len(records))
        return records

    async def _lei_map(self) -> dict[str, str]:
        """Normalized issuer name -> LEI."""
        out: dict[str, str] = {}
        for rec in await self._fetch_all_records("codes-lei"):
            name = rec.get("identificationsociete_iso_nom_soc")
            lei = rec.get("identificationsociete_iso_cd_lei")
            if name and lei:
                out[_normalize_name(name)] = lei
        return out

    async def _flux_enrichment(self) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
        """From recent flux-amf records:
        * norm name -> {isin, ticker, mch}
        * isin -> {ticker, mch}
        """
        by_name: dict[str, dict[str, Any]] = {}
        by_isin: dict[str, dict[str, Any]] = {}
        resp = await fetch_with_retry(
            self.client,
            "GET",
            f"{ODS_BASE}/flux-amf-new-prod/records",
            params={"limit": 100, "offset": 0, "orderby": "uin_dat_amf desc"},
        )
        if resp.status_code >= 400:
            logger.warning("flux enrichment failed: HTTP %s", resp.status_code)
            return by_name, by_isin
        for rec in resp.json().get("results", []):
            name = rec.get("identificationsociete_iso_nom_soc")
            isin = rec.get("identificationsociete_iso_cd_isi") or ""
            ticker = rec.get("identificationsociete_iso_code_tkr_iso_cd_tkr")
            mch = rec.get("identificationsociete_iso_code_tkr_iso_cd_mch")
            entry = {
                "isin": isin if ISIN_RE.match(isin or "") else None,
                "ticker": ticker,
                "mch": mch,
            }
            if name:
                by_name[_normalize_name(name)] = entry
            if ISIN_RE.match(isin or ""):
                by_isin[isin] = entry
        logger.info(
            "flux enrichment: %s issuers keyed by name, %s by ISIN", len(by_name), len(by_isin)
        )
        return by_name, by_isin

    # ------------------------------------------------------------------ #
    # upserts
    # ------------------------------------------------------------------ #
    async def _upsert_security(
        self, company: Company, isin: str | None, symbol: str, market: str | None
    ) -> None:
        existing = (
            await self.session.execute(
                select(Security).where(Security.company_id == company.id, Security.symbol == symbol)
            )
        ).scalar_one_or_none()
        if existing is None:
            self.session.add(
                Security(
                    company_id=company.id,
                    symbol=symbol,
                    isin=isin,
                    currency="EUR",
                    market=market,
                )
            )
            logger.debug("created security %s for %s", symbol, company.name)
            return
        changed = False
        if isin and existing.isin != isin:
            existing.isin = isin
            changed = True
        if market and existing.market != market:
            existing.market = market
            changed = True
        if changed:
            await self.session.flush()

    # ------------------------------------------------------------------ #
    # main entry
    # ------------------------------------------------------------------ #
    async def collect(self) -> CollectionResult:
        result = CollectionResult(source=self.source)
        enriched = False
        lei_map: dict[str, str] = {}
        flux_by_name: dict[str, dict[str, Any]] = {}
        flux_by_isin: dict[str, dict[str, Any]] = {}
        companies_raw: list[dict[str, Any]] = []
        async with self:
            try:
                lei_map, (flux_by_name, flux_by_isin) = await asyncio.gather(
                    self._lei_map(), self._flux_enrichment()
                )
                enriched = True
            except SourceUnavailable as exc:
                result.status = "partial"
                result.error_message = f"ODS referential unavailable: {exc}"
                logger.warning("%s", result.error_message)
            await self._upsert_datasource(
                description="French listed companies referential (AMF Info-Financière ODS)",
                reliability="verified",
            )
            companies_raw = await self._fetch_all_records("liste-code-isi")

        inserted = updated = 0
        for raw in companies_raw:
            name = raw.get("identificationsociete_iso_nom_soc")
            if not name:
                continue
            norm = _normalize_name(name)
            isin = None
            market = None
            entry = flux_by_name.get(norm)
            if entry:
                isin = entry["isin"] or isin
                ticker = entry["ticker"]
                mch = entry["mch"]
                market = MARKET_BY_MCH.get(mch or "", "euronext_paris")
            else:
                ticker = None
            # The AMF internal code is sometimes a real ISIN (flux records).
            if not isin and ISIN_RE.match(raw.get("identificationsociete_iso_cd_isi") or ""):
                isin = raw.get("identificationsociete_iso_cd_isi")
                entry = flux_by_isin.get(isin)
                if entry:
                    ticker = entry["ticker"]
                    market = MARKET_BY_MCH.get((entry["mch"] or ""), market or "euronext_paris")
            lei = lei_map.get(norm)

            company, created = await self.upsert_company(
                name=name,
                isin=isin,
                lei=lei,
                market=market,
            )
            if created:
                inserted += 1
            else:
                updated += 1

            if ticker:
                await self._upsert_security(company, isin, f"{ticker}.PA", market)

            result.processed += 1
            if not enriched:
                result.skipped += 1  # no enrichment available this run

        try:
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        if result.status != "partial":
            result.status = "completed"
        result.inserted = inserted
        result.updated = updated
        result.details = {
            "companies_seen": result.processed,
            "companies_inserted": inserted,
            "companies_updated": updated,
            "enriched": enriched,
        }
        return result
