"""Share-dilution metrics.

Dilution over 1 and 3 years from the shares-outstanding fact:
dilution = (shares_t / shares_t-n) - 1. Positive = share count increased
(dilutive), negative = buybacks reduced the count. NULL when either share
count is missing or the starting count is not positive.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.financial_engine.config import SHARES_OUTSTANDING
from app.financial_engine.facts import FactStore, MetricResult
from app.financial_engine.ratios import growth


async def _shares_series(store: FactStore) -> dict[int, float]:
    return await store.fy_series(SHARES_OUTSTANDING)


async def dilution_1y(
    session: AsyncSession, store: FactStore, period
) -> MetricResult:
    series = await _shares_series(store)
    fy = period.fiscal_year
    raw = growth(series.get(fy - 1), series.get(fy)) if fy is not None else None
    value = None if raw is None else raw * 100.0
    return MetricResult(
        value=value,
        unit="percent",
        formula="Dilution 1y = (shares_t / shares_t-1 - 1) * 100",
        inputs={"fiscal_year_end": fy, "fiscal_year_start": fy - 1 if fy is not None else None},
    )


async def dilution_3y(
    session: AsyncSession, store: FactStore, period
) -> MetricResult:
    series = await _shares_series(store)
    fy = period.fiscal_year
    raw = growth(series.get(fy - 3), series.get(fy)) if fy is not None else None
    value = None if raw is None else raw * 100.0
    return MetricResult(
        value=value,
        unit="percent",
        formula="Dilution 3y = (shares_t / shares_t-3 - 1) * 100",
        inputs={"fiscal_year_end": fy, "fiscal_year_start": fy - 3 if fy is not None else None},
    )
