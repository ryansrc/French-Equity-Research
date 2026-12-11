"""fer-worker entrypoint: run a single collection cycle across all sources,
then recompute financial metrics on the freshly collected data.

Usage (also the fer-worker container command):
    python -m app.worker

Environment (from .env / docker-compose):
    COLLECTION_ENABLED, COLLECTION_INTERVAL_HOURS, DATABASE_URL, ...
"""

from __future__ import annotations

import asyncio
import logging

from app.collectors.orchestrator import run_cycle
from app.core.config import settings
from app.database import AsyncSessionLocal
from app.financial_engine import compute_all

logger = logging.getLogger("fer.worker")


async def run_once(sources: list[str] | None = None, due_only: bool = False):
    """Execute one collection cycle and recompute metrics.

    Returns the per-source CollectionResult dict.
    """
    async with AsyncSessionLocal() as session:
        results = await run_cycle(session, sources=sources, due_only=due_only)
        for name, res in results.items():
            logger.info(
                "[worker] %s -> status=%s processed=%s inserted=%s updated=%s skipped=%s failed_items=%s error=%s",
                name,
                res.status,
                res.processed,
                res.inserted,
                res.updated,
                res.skipped,
                res.failed_items,
                res.error_message,
            )

        if settings.collection_enabled:
            computed = await compute_all(session)
            await session.commit()
            logger.info(
                "[worker] recomputed metrics for %s companies (%s periods)", len(computed), sum(len(v) for v in computed.values())
            )
        else:
            logger.info("[worker] collection disabled by COLLECTION_ENABLED; skipping recompute")
            computed = {}

        await session.commit()
    return results


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    asyncio.run(run_once())


if __name__ == "__main__":
    main()
