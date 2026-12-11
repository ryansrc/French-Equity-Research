"""Import ESEF/XBRL annual reports from data.gouv.fr SocietesCotees_FR.

Reads societe_cotee.csv (already downloaded), matches companies by ISIN,
downloads each ESEF instance from filings.xbrl.org, extracts facts with
Arelle, then runs the financial engine to compute all metrics.

Run inside the fer-api container:

    docker cp import_esef.py fer-api:/app/import_esef.py
    docker exec fer-api python /app/import_esef.py
"""

from __future__ import annotations

import asyncio
import csv
import logging
import sys
from pathlib import Path

sys.path.insert(0, "/app")

from app.collectors.esef import EsefCollector  # noqa: E402
from app.database import AsyncSessionLocal  # noqa: E402
from app.financial_engine import compute_all  # noqa: E402

CSV_PATH = Path("/app/societe_cotee.csv")
LOG = logging.getLogger("import_esef")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


async def main() -> None:
    # 1. Read CSV -> isin -> esef_url
    isin_to_url: dict[str, str] = {}
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            isin = (row.get("isin_principal") or "").strip()
            url = (row.get("esef_lien_rapport") or "").strip()
            if isin and url:
                isin_to_url[isin] = url

    LOG.info("CSV: %s companies with ESEF URL", len(isin_to_url))

    # 2. Collect + extract facts for each company
    async with AsyncSessionLocal() as session:
        collector = EsefCollector(session)

        done = failed = 0
        for isin, url in isin_to_url.items():
            try:
                result = await collector.collect(urls=[url], company_isin=isin)
                if result.status == "completed":
                    done += 1
                    LOG.info("[%s] %s -> %s", isin, result.status, result.details)
                else:
                    failed += 1
                    LOG.warning("[%s] %s -> %s", isin, result.status, result.error_message)
            except Exception as exc:  # one bad company must not kill the batch
                failed += 1
                LOG.exception("[%s] crashed: %s", isin, exc)

        LOG.info("Collection done: %s succeeded, %s failed", done, failed)

        await session.commit()

        # 3. Run financial engine on all companies with facts
        LOG.info("Running financial engine...")
        computed = await compute_all(session)
        total_periods = sum(len(v) for v in computed.values())
        LOG.info(
            "Engine done: %s companies, %s period-metrics computed",
            len(computed),
            total_periods,
        )
        await session.commit()


if __name__ == "__main__":
    asyncio.run(main())
