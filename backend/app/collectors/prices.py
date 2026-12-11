"""Stock price collector.

Sources (tried in order, no key, no AI):

1. Yahoo Finance chart API
   ``https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=2y&interval=1d``
2. Stooq daily CSV ``https://stooq.com/q/d/l/?s={symbol}&i=d`` (fallback when
   Yahoo is unreachable; Stooq is occasionally behind a JS wall — failures are
   skipped gracefully, never faked).

For every security in the referential we fetch the daily history and upsert
DailyPrice rows keyed by (security_id, date). Missing quote components stay
NULL — they are never coerced to 0.
"""

from __future__ import annotations

import asyncio
import csv
import io
import logging
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.collectors.base import BaseCollector, CollectionResult, SourceUnavailable, fetch_with_retry
from app.models import Company, DailyPrice, Security

logger = logging.getLogger("fer.collectors.prices")

YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
STOOQ_DAILY = "https://stooq.com/q/d/l/?s={symbol}&i=d"

SECURITY_SLEEP = 0.3  # seconds between securities (politeness)


def _yahoo_rows(symbol: str, payload: dict) -> list[tuple[date, dict]]:
    """Parse a Yahoo chart response into (date, fields) rows."""
    if not payload.get("chart") or not payload["chart"].get("result"):
        return []
    quote = payload["chart"]["result"][0]
    timestamps = quote.get("timestamp") or []
    indicators = quote.get("indicators", {})
    quotes = (indicators.get("quote") or [{}])[0]
    adjcloses = ((indicators.get("adjclose") or [{}])[0].get("adjclose") or [])
    rows = []
    for i, ts in enumerate(timestamps):
        if ts is None:
            continue
        try:
            d = datetime.fromtimestamp(ts, tz=timezone.utc).date()
        except (ValueError, OSError, TypeError):
            continue
        def get(arr, idx):
            try:
                v = arr[idx]
            except (IndexError, TypeError):
                return None
            return v
        rows.append((
            d,
            {
                "open": get(quotes.get("open") or [], i),
                "high": get(quotes.get("high") or [], i),
                "low": get(quotes.get("low") or [], i),
                "close": get(quotes.get("close") or [], i),
                "adjusted_close": get(adjcloses, i),
                "volume": get(quotes.get("volume") or [], i),
            },
        ))
    return rows


def _stooq_rows(text: str) -> list[tuple[date, dict]]:
    """Parse Stooq daily CSV (newest first)."""
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    for rec in reader:
        try:
            d = datetime.strptime(rec["Date"].strip(), "%Y-%m-%d").date()
        except (KeyError, ValueError):
            continue
        def num(key):
            try:
                v = rec[key].strip()
                return float(v) if v else None
            except (KeyError, ValueError, AttributeError):
                return None
        rows.append((
            d,
            {
                "open": num("Open"),
                "high": num("High"),
                "low": num("Low"),
                "close": num("Close"),
                "adjusted_close": num("Close"),
                "volume": _int(rec.get("Volume")),
            },
        ))
    return rows


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


class PricesCollector(BaseCollector):
    source = "prices"
    base_url = "https://query1.finance.yahoo.com"

    def __init__(self, session, raw_dir=None) -> None:
        super().__init__(session, raw_dir)

    async def _fetch_yahoo(self, symbol: str) -> list[tuple[date, dict]]:
        url = YAHOO_CHART.format(symbol=symbol)
        resp = await fetch_with_retry(
            self.client,
            "GET",
            url,
            params={"range": "2y", "interval": "1d", "events": "div,splits", "includePrePost": "false"},
        )
        if resp.status_code >= 400:
            raise SourceUnavailable(f"Yahoo HTTP {resp.status_code} for {symbol}")
        payload = resp.json()
        return _yahoo_rows(symbol, payload)

    async def _fetch_stooq(self, symbol: str) -> list[tuple[date, dict]]:
        url = STOOQ_DAILY.format(symbol=symbol)
        resp = await fetch_with_retry(self.client, "GET", url)
        if resp.status_code >= 400:
            raise SourceUnavailable(f"Stooq HTTP {resp.status_code} for {symbol}")
        text = resp.text
        if "text/html" in (resp.headers.get("content-type") or "") or "<!DOCTYPE" in text[:1024]:
            raise SourceUnavailable(f"Stooq returned HTML (JS wall?) for {symbol}")
        return _stooq_rows(text)

    async def collect(self) -> CollectionResult:
        result = CollectionResult(source=self.source)
        processed = inserted = updated = failed_securities = 0
        async with self:
            await self._upsert_datasource(
                description="End-of-day stock prices (Yahoo Finance, Stooq fallback)",
                reliability="partial",
            )
            securities = (
                await self.session.execute(
                    select(Security).join(Company, Security.company_id == Company.id).order_by(Company.name, Security.symbol)
                )
            ).scalars().all()

            for security in securities:
                rows: list[tuple[date, dict]] | None = None
                error = None
                source_used = None
                try:
                    rows = await self._fetch_yahoo(security.symbol)
                    source_used = "yahoo"
                except SourceUnavailable as exc:
                    error = str(exc)
                    try:
                        rows = await self._fetch_stooq(security.symbol)
                        source_used = "stooq"
                        error = None
                    except SourceUnavailable as exc2:
                        error = f"{error}; stooq: {exc2}"
                except Exception as exc:  # malformed payload for one security
                    error = f"yahoo parse error: {exc!r}"
                    logger.warning("prices %s: %s", security.symbol, error)
                if rows is None:
                    logger.warning("prices %s: %s", security.symbol, error)
                    failed_securities += 1
                    await asyncio.sleep(SECURITY_SLEEP)
                    continue

                # existing (security_id, date) pairs for exact inserted/updated counts
                existing = {
                    (sid, d)
                    for sid, d in (
                        await self.session.execute(
                            select(DailyPrice.security_id, DailyPrice.date).where(
                                DailyPrice.security_id == security.id
                            )
                        )
                    ).all()
                }

                upserts = []
                for d, fields in rows:
                    upserts.append(
                        dict(
                            security_id=security.id,
                            date=d,
                            open=fields["open"],
                            high=fields["high"],
                            low=fields["low"],
                            close=fields["close"],
                            adjusted_close=fields["adjusted_close"],
                            volume=fields["volume"],
                        )
                    )
                for entry in upserts:
                    key = (entry["security_id"], entry["date"])
                    if key in existing:
                        set_cols = {k: v for k, v in entry.items() if k not in ("security_id", "date") and v is not None}
                        if set_cols:
                            await self.session.execute(
                                pg_insert(DailyPrice)
                                .values(**entry)
                                .on_conflict_do_update(
                                    index_elements=[DailyPrice.security_id, DailyPrice.date],
                                    set_=set_cols,
                                )
                            )
                            updated += 1
                    else:
                        await self.session.execute(pg_insert(DailyPrice).values(**entry))
                        inserted += 1
                    processed += 1

                await self.session.commit()
                logger.debug("prices %s: %s price rows via %s", security.symbol, len(upserts), source_used)
                await asyncio.sleep(SECURITY_SLEEP)

        result.processed = processed
        result.inserted = inserted
        result.updated = updated
        result.details = {
            "securities_seen": len(securities),
            "securities_failed": failed_securities,
            "price_rows_seen": processed,
            "price_rows_inserted": inserted,
            "price_rows_updated": updated,
        }
        result.status = (
            "failed" if processed == 0 and failed_securities > 0 else
            "partial" if failed_securities else "completed"
        )
        return result
