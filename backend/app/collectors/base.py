"""Base classes for FER data collectors.

Shared concerns every collector deals with:
* polite HTTP fetching with retry / exponential backoff (httpx),
* SHA256 archiving of raw documents into the raw volume,
* ingestion-run bookkeeping (started -> completed / partial / failed),
* data-source registry updates,
* helpers to resolve/upsert companies referenced by external records.

Collectors never invent data: missing values stay None, unreachable or
malformed sources produce an error record and are skipped, never faked.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import mimetypes
import random
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database import AsyncSessionLocal
from app.models import Company, DataSource, Document, IngestionRun

logger = logging.getLogger("fer.collectors")

# --------------------------------------------------------------------------- #
# Result / archive dataclasses
# --------------------------------------------------------------------------- #

STATUSES_COMPLETED = "completed"
STATUSES_PARTIAL = "partial"
STATUSES_FAILED = "failed"


@dataclass
class RawArchive:
    """Outcome of archiving a raw document to the raw volume."""

    path: str          # filesystem path within RAW_DIR
    sha256: str        # SHA256 of the archived bytes
    size: int          # byte size


@dataclass
class CollectionResult:
    source: str
    status: str = STATUSES_COMPLETED
    processed: int = 0
    inserted: int = 0
    updated: int = 0
    skipped: int = 0
    failed_items: int = 0
    error_message: str | None = None
    details: dict[str, Any] | None = None


class SourceUnavailable(RuntimeError):
    """The external source is unreachable or returned an error we cannot
    retry past (exhausted retries, hard 4xx, ...)."""


class SourceMalformed(RuntimeError):
    """A single record/document from the source is malformed; skip it."""


# --------------------------------------------------------------------------- #
# HTTP with retry / exponential backoff
# --------------------------------------------------------------------------- #

RETRYABLE_STATUS = {429} | set(range(500, 600))


def _backoff_delay(attempt: int, base_delay: float = 1.0, max_delay: float = 30.0) -> float:
    delay = min(base_delay * (2 ** (attempt - 1)), max_delay)
    return delay + random.uniform(0, delay * 0.25)


async def fetch_with_retry(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    max_attempts: int = 5,
    base_delay: float = 1.0,
    raise_on_unavailable: bool = True,
    **kwargs: Any,
) -> httpx.Response:
    """Fetch a URL with exponential backoff.

    Retries on transport errors and on 429/5xx responses. Non-retryable
    responses (404, 403, ...) are returned to the caller as-is. When every
    retry is exhausted, raises SourceUnavailable unless
    `raise_on_unavailable` is False, in which case the last response is
    returned even on error.
    """
    last_exc: BaseException | None = None
    last_response: httpx.Response | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            response = await client.request(method, url, **kwargs)
        except httpx.RequestError as exc:  # connect / timeout / DNS ...
            last_exc = exc
            logger.warning("fetch attempt %d/%d failed for %s: %s", attempt, max_attempts, url, exc)
            if attempt >= max_attempts:
                break
            await asyncio.sleep(_backoff_delay(attempt, base_delay))
            continue
        last_response = response
        if response.status_code in RETRYABLE_STATUS and attempt < max_attempts:
            last_exc = SourceUnavailable(f"HTTP {response.status_code} for {url}")
            logger.warning("retryable HTTP %d for %s (attempt %d/%d)", response.status_code, url, attempt, max_attempts)
            await asyncio.sleep(_backoff_delay(attempt, base_delay))
            continue
        return response
    if last_response is not None and not raise_on_unavailable:
        return last_response
    raise SourceUnavailable(
        f"source unavailable after {max_attempts} attempts: {url} ({last_exc})"
    ) from last_exc


# --------------------------------------------------------------------------- #
# Raw document archiving (SHA256 content-addressed)
# --------------------------------------------------------------------------- #

_BAD_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_name(name: str) -> str:
    return _BAD_FILENAME_CHARS.sub("_", name)[:80] or "document"


def _extension_for(url: str, content: bytes, default: str = "") -> str:
    guessed = mimetypes.guess_extension(urlparse(url).path)
    if guessed:
        return guessed
    # fall back to a tiny sniff of common formats
    if content[:4] == b"%PDF":
        return ".pdf"
    if content[:5] == b"<?xml" or content[:6] in (b"<html>", b"<xbrl>"):
        return ".xml"
    return default


class BaseCollector:
    """Base class for all FER collectors.

    Subclasses set `source` (matches Document.source / IngestionRun.source)
    and implement `collect()`.
    """

    source: str = ""
    base_url: str | None = None

    # How many records to fetch per source per run (keeps a cycle bounded).
    page_limit: int = 100

    def __init__(self, session: AsyncSession, raw_dir: str | Path | None = None) -> None:
        self.session = session
        self.raw_dir = Path(raw_dir or settings.raw_dir)
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> "BaseCollector":
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0),
            headers={"User-Agent": settings.user_agent, "Accept": "*/*"},
            follow_redirects=True,
        )
        return self

    async def __aexit__(self, *exc_info: Any) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError("collector used outside of async context manager")
        return self._client

    # ------------------------------------------------------------------ #
    # ingestion-run bookkeeping
    # ------------------------------------------------------------------ #
    async def _upsert_datasource(self, description: str | None = None, reliability: str | None = None) -> DataSource:
        row = (
            await self.session.execute(select(DataSource).where(DataSource.name == self.source))
        ).scalar_one_or_none()
        now = datetime.now(tz=timezone.utc)
        if row is None:
            row = DataSource(
                name=self.source,
                base_url=self.base_url,
                description=description,
                reliability=reliability,
                last_collected_at=now,
            )
            self.session.add(row)
            await self.session.flush()
        else:
            row.last_collected_at = now
            if description is not None:
                row.description = description
            if reliability is not None:
                row.reliability = reliability
        return row

    async def _start_run(self) -> IngestionRun:
        run = IngestionRun(source=self.source, status="started")
        self.session.add(run)
        await self.session.flush()
        await self.session.commit()  # persist immediately so crashes are visible
        logger.info("[%s] ingestion run %s started", self.source, run.id)
        return run

    async def _finish_run(
        self,
        run: IngestionRun,
        result: CollectionResult,
    ) -> None:
        run.status = result.status
        run.finished_at = datetime.now(tz=timezone.utc)
        run.records_processed = result.processed
        run.records_inserted = result.inserted
        run.records_updated = result.updated
        run.error_message = result.error_message
        run.details = result.details
        await self.session.commit()
        logger.info(
            "[%s] ingestion run %s finished: status=%s processed=%s inserted=%s updated=%s skipped=%s failed_items=%s",
            self.source,
            run.id,
            result.status,
            result.processed,
            result.inserted,
            result.updated,
            result.skipped,
            result.failed_items,
        )

    async def run(self) -> CollectionResult:
        """Execute one collection cycle for this source with run tracking."""
        return await self.run_collect()

    async def run_collect(self, *args, **kwargs) -> CollectionResult:
        """Execute one collection cycle with run tracking, forwarding
        arguments to ``collect()``."""
        result = CollectionResult(source=self.source)
        run = await self._start_run()
        try:
            result = await self.collect(*args, **kwargs)
        except SourceUnavailable as exc:
            result.status = STATUSES_FAILED
            result.error_message = str(exc)
            logger.error("[%s] collection failed: %s", self.source, exc)
        except Exception as exc:  # never crash the whole cycle on one source
            result.status = STATUSES_FAILED
            result.error_message = f"unexpected: {exc!r}"
            logger.exception("[%s] collection crashed: %s", self.source, exc)
        finally:
            await self._finish_run(run, result)
        return result

    # ------------------------------------------------------------------ #
    # raw archiving
    # ------------------------------------------------------------------ #
    def archive_raw(
        self,
        content: bytes,
        url: str,
        subdir: str | None = None,
    ) -> RawArchive:
        """Write raw bytes to RAW_DIR/<subdir>/YYYY/MM/DD/<sha256><ext>.

        Content-addressed: re-archiving the same bytes is a no-op on disk.
        """
        sha256 = hashlib.sha256(content).hexdigest()
        ext = _extension_for(url, content)
        today = datetime.now(tz=timezone.utc)
        subdir = subdir or self.source
        directory = self.raw_dir / subdir / f"{today:%Y}" / f"{today:%m}" / f"{today:%d}"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{sha256}{ext}"
        if not path.exists():
            path.write_bytes(content)
            # small sidecar so operators can identify an archived blob
            sidecar = directory / f"{sha256}{ext}.meta.json"
            sidecar.write_text(
                json.dumps(
                    {
                        "sha256": sha256,
                        "size": len(content),
                        "url": url,
                        "archived_at": today.isoformat(),
                    },
                    indent=2,
                )
            )
        return RawArchive(path=str(path), sha256=sha256, size=len(content))

    # ------------------------------------------------------------------ #
    # company resolution helpers
    # ------------------------------------------------------------------ #
    async def resolve_company_by_isin(self, isin: str | None) -> Company | None:
        if not isin:
            return None
        return (
            await self.session.execute(select(Company).where(Company.isin == isin))
        ).scalar_one_or_none()

    async def resolve_company_by_name(self, name: str, market: str | None = None) -> Company | None:
        stmt = select(Company).where(Company.name == name)
        if market:
            stmt = stmt.where(Company.market == market)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def upsert_company(
        self,
        *,
        name: str,
        isin: str | None = None,
        lei: str | None = None,
        market: str | None = None,
        siren: str | None = None,
    ) -> tuple[Company, bool]:  # (company, created)
        """Idempotent company upsert. Preferred key: ISIN, then name+market."""
        company: Company | None = None
        if isin:
            company = await self.resolve_company_by_isin(isin)
        if company is None:
            company = await self.resolve_company_by_name(name, market or "euronext_paris")
        if company is None:
            company = Company(
                name=name,
                isin=isin,
                lei=lei,
                market=market or "euronext_paris",
                siren=siren,
            )
            self.session.add(company)
            await self.session.flush()
            logger.debug("created company %s (%s)", name, isin)
            return company, True
        changed = False
        if isin and company.isin != isin:
            company.isin = isin
            changed = True
        if lei and company.lei != lei:
            company.lei = lei
            changed = True
        if market and company.market != market:
            company.market = market
            changed = True
        if changed:
            await self.session.flush()
            return company, False
        return company, False
