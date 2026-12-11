"""FER collection worker — ``python -m app.worker``.

Runs one or all collection cycles:

* ``python -m app.worker --once``        single cycle over all sources, exit
* ``python -m app.worker --once --sources amf,prices``  only selected sources
* ``python -m app.worker``               loop forever, one cycle every
                                          COLLECTION_INTERVAL_HOURS (unless
                                          COLLECTION_ENABLED=0, then idle)

Each source is tracked in ``ingestion_runs``; one failing source never stops
the others (idempotent, retry/backoff inside collectors).
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from datetime import datetime, timezone

from app.collectors.orchestrator import ALL_SOURCES, run_cycle
from app.core.config import settings
from app.database import AsyncSessionLocal

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("fer.worker")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.worker")
    parser.add_argument(
        "--once",
        action="store_true",
        help="run a single collection cycle and exit (default: loop forever)",
    )
    parser.add_argument(
        "--sources",
        default=",".join(ALL_SOURCES),
        help=f"comma-separated sources (default: all: {','.join(ALL_SOURCES)})",
    )
    parser.add_argument(
        "--interval-hours",
        type=int,
        default=settings.collection_interval_hours,
        help="sleep interval between cycles in loop mode",
    )
    parser.add_argument(
        "--esef-urls",
        default=None,
        help="comma-separated ESEF instance URLs to ingest (requires --esef-company-isin)",
    )
    parser.add_argument(
        "--esef-company-isin",
        default=None,
        help="ISIN of the company the ESEF URLs belong to",
    )
    return parser


async def _run_once(args: argparse.Namespace) -> int:
    sources = [s.strip() for s in args.sources.split(",") if s.strip()]
    unknown = [s for s in sources if s not in ALL_SOURCES]
    if unknown:
        logger.error("unknown sources: %s (known: %s)", unknown, ALL_SOURCES)
        return 2
    esef_urls = [u.strip() for u in args.esef_urls.split(",") if u.strip()] if args.esef_urls else None

    async with AsyncSessionLocal() as session:
        results = await run_cycle(
            session,
            sources=sources,
            esef_urls=esef_urls,
            esef_company_isin=args.esef_company_isin,
        )

    failed = 0
    for name in sources or ALL_SOURCES:
        res = results.get(name)
        if res is None:
            logger.info("[%s] skipped (not selected)", name)
            continue
        logger.info(
            "[%s] status=%s processed=%s inserted=%s updated=%s skipped=%s failed_items=%s%s",
            name,
            res.status,
            res.processed,
            res.inserted,
            res.updated,
            res.skipped,
            res.failed_items,
            f" error={res.error_message}" if res.error_message else "",
        )
        if res.status == "failed":
            failed += 1
    return 1 if failed else 0


async def _loop(args: argparse.Namespace) -> int:
    while True:
        now = datetime.now(tz=timezone.utc).isoformat()
        if not settings.collection_enabled:
            logger.info("[%s] collection disabled (COLLECTION_ENABLED=0), idling", now)
            await asyncio.sleep(args.interval_hours * 3600)
            continue
        logger.info("[%s] starting collection cycle", now)
        code = await _run_once(args)
        if code != 0:
            logger.warning("cycle finished with failures (exit %s)", code)
        logger.info("sleeping %sh until next cycle", args.interval_hours)
        await asyncio.sleep(args.interval_hours * 3600)


def _run(coro) -> int:
    if sys.platform == "win32":
        return asyncio.run(coro, loop_factory=asyncio.SelectorEventLoop)
    return asyncio.run(coro)


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.once:
        return _run(_run_once(args))
    try:
        return _run(_loop(args))
    except (KeyboardInterrupt, asyncio.CancelledError):
        logger.info("worker stopped by signal")
        return 0


if __name__ == "__main__":
    sys.exit(main())
