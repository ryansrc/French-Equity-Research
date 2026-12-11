"""fer-scheduler entrypoint: run collection cycles on a fixed interval.

Usage (also the fer-scheduler container command):
    python -m app.scheduler

Schedule is driven by COLLECTION_INTERVAL_HOURS (default 24h). Only sources
whose latest run is older than the interval are collected (idempotent re-runs
never duplicate data).
"""

from __future__ import annotations

import asyncio
import logging
import signal

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.collectors.orchestrator import run_cycle
from app.core.config import settings
from app.database import AsyncSessionLocal

logger = logging.getLogger("fer.scheduler")

scheduler = AsyncIOScheduler()


async def _job() -> None:
    """One scheduled collection cycle (due-only)."""
    logger.info("[scheduler] starting scheduled collection cycle")
    async with AsyncSessionLocal() as session:
        results = await run_cycle(session, due_only=True)
        for name, res in results.items():
            logger.info(
                "[scheduler] %s -> status=%s processed=%s inserted=%s updated=%s failed_items=%s error=%s",
                name,
                res.status,
                res.processed,
                res.inserted,
                res.updated,
                res.failed_items,
                res.error_message,
            )


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    interval_hours = max(settings.collection_interval_hours, 1)
    scheduler.add_job(
        _job,
        trigger=IntervalTrigger(hours=interval_hours),
        id="fer_collection_cycle",
        replace_existing=True,
        next_run_time=None,  # first run fires after the interval elapses
    )

    loop = asyncio.get_event_loop()

    def _shutdown(signum, frame):  # pragma: no cover - signal handling
        logger.info("[scheduler] received signal %s, shutting down", signum)
        scheduler.shutdown(wait=False)
        loop.stop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _shutdown, sig, None)
        except NotImplementedError:  # Windows / non-Unix loop
            logger.debug("[scheduler] signal handlers not supported on this loop")

    scheduler.start()
    logger.info(
        "[scheduler] started; collection every %s hour(s) (COLLECTION_INTERVAL_HOURS)",
        interval_hours,
    )
    try:
        loop.run_forever()
    finally:
        scheduler.shutdown(wait=False)
        loop.close()


if __name__ == "__main__":
    main()
