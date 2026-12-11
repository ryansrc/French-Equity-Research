"""FER collection scheduler — ``python -m app.scheduler``.

Timer-driven collection: every ``COLLECTION_INTERVAL_HOURS`` it runs a
``due_only`` cycle, i.e. only sources whose latest ingestion run is older than
the interval (or that never ran / crashed) are collected. Intended for the
``fer-scheduler`` container; the ``fer-worker`` container runs the same cycle
on every tick.

Usage:

* ``python -m app.scheduler``          loop forever
* ``python -m app.scheduler --once``   single due-only cycle, then exit
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from app.collectors.orchestrator import ALL_SOURCES, run_cycle
from app.core.config import settings
from app.database import AsyncSessionLocal

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("fer.scheduler")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.scheduler")
    parser.add_argument(
        "--once",
        action="store_true",
        help="run a single due-only cycle and exit",
    )
    parser.add_argument(
        "--interval-hours",
        type=int,
        default=settings.collection_interval_hours,
        help="sleep interval between due checks",
    )
    parser.add_argument(
        "--sources",
        default=",".join(ALL_SOURCES),
        help=f"comma-separated sources to consider (default: all: {','.join(ALL_SOURCES)})",
    )
    return parser


async def _run_once(args: argparse.Namespace) -> int:
    sources = [s.strip() for s in args.sources.split(",") if s.strip()]
    unknown = [s for s in sources if s not in ALL_SOURCES]
    if unknown:
        logger.error("unknown sources: %s (known: %s)", unknown, ALL_SOURCES)
        return 2
    async with AsyncSessionLocal() as session:
        results = await run_cycle(session, sources=sources, due_only=True)
    failed = 0
    for name in sources:
        res = results.get(name)
        if res is None:
            logger.info("[%s] skipped (not due)", name)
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
        code = await _run_once(args)
        if code != 0:
            logger.warning("cycle finished with failures (exit %s)", code)
        logger.info("sleeping %sh until next due check", args.interval_hours)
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
        logger.info("scheduler stopped by signal")
        return 0


if __name__ == "__main__":
    sys.exit(main())
