"""Collection cycle orchestrator.

Runs every registered source through its collector with ingestion-run
tracking, and decides (for the scheduler) which sources are due.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.collectors import (
    AmfCollector,
    BaseCollector,
    CollectionResult,
    EsefCollector,
    PricesCollector,
    ReferentialCollector,
)
from app.collectors.base import SourceUnavailable
from app.core.config import settings
from app.models import IngestionRun

logger = logging.getLogger("fer.orchestrator")

COLLECTOR_CLASSES: dict[str, type[BaseCollector]] = {
    "referential": ReferentialCollector,
    "amf": AmfCollector,
    "esef": EsefCollector,
    "prices": PricesCollector,
}

ALL_SOURCES = list(COLLECTOR_CLASSES)


async def _is_due(session, source: str, now: datetime, interval_hours: int) -> bool:
    """A source is due when it was never collected, its latest run crashed
    (started without finished_at), or its latest finished run is older than
    the collection interval."""
    latest = (
        await session.execute(
            select(IngestionRun)
            .where(IngestionRun.source == source)
            .order_by(IngestionRun.started_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if latest is None:
        return True
    if latest.finished_at is None:
        return True  # previous run never finished -> re-run (idempotent)
    return latest.finished_at < now - timedelta(hours=interval_hours)


async def run_cycle(
    session,
    sources: list[str] | None = None,
    due_only: bool = False,
    esef_urls: list[str] | None = None,
    esef_company_isin: str | None = None,
) -> dict[str, CollectionResult]:
    """Run one collection cycle over the selected sources.

    Parameters
    ----------
    due_only:
        only collect sources whose latest run is older than
        ``COLLECTION_INTERVAL_HOURS`` (scheduler mode).
    esef_urls / esef_company_isin:
        when set, the ESEF collector ingests the given instance URLs for the
        given company instead of its discovery mode.
    """
    results: dict[str, CollectionResult] = {}
    now = datetime.now(tz=timezone.utc)
    interval_hours = max(settings.collection_interval_hours, 1)

    for name, cls in COLLECTOR_CLASSES.items():
        if sources is not None and name not in sources:
            continue
        if due_only and not await _is_due(session, name, now, interval_hours):
            logger.info("[%s] not due yet (interval %sh), skipping", name, interval_hours)
            continue

        collector = cls(session)
        try:
            if name == "esef" and (esef_urls or esef_company_isin):
                result = await collector.run_collect(urls=esef_urls, company_isin=esef_company_isin)
            else:
                result = await collector.run()
        except SourceUnavailable as exc:
            result = CollectionResult(source=name, status="failed", error_message=str(exc))
            logger.error("[%s] collection failed: %s", name, exc)
        except Exception as exc:  # pragma: no cover - defensive
            result = CollectionResult(source=name, status="failed", error_message=f"unexpected: {exc!r}")
            logger.exception("[%s] collection crashed: %s", name, exc)
        results[name] = result

    return results
