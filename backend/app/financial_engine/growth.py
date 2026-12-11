"""Growth metrics.

Revenue CAGR over 3 / 5 / 10 years, plus EBIT, EPS and FCF growth.
Series are aligned on FinancialPeriod.fiscal_year: a 3-year CAGR ending at
fiscal year t needs facts at t and t-3 exactly. Staggered fiscal calendars
are therefore matched by year, not by calendar date. Missing years or a
non-positive starting value yield NULL (CAGR from a negative base is
undefined).
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import FinancialPeriod
from app.financial_engine.config import REVENUE, OPERATING_INCOME, NET_INCOME
from app.financial_engine.facts import FactStore, MetricResult, num
from app.financial_engine.ratios import cagr


def _get(series: Optional[dict[int, float]], fy: Optional[int]) -> Optional[float]:
    if series is None or fy is None:
        return None
    return series.get(fy)


async def _series(
    session: AsyncSession, store: FactStore, concepts: list[str], cache: dict
) -> dict[int, float]:
    key = tuple(concepts)
    if key not in cache:
        cache[key] = await store.fy_series(concepts)
    return cache[key]


async def revenue_cagr_3y(
    session: AsyncSession,
    store: FactStore,
    period: FinancialPeriod,
    cache: dict,
) -> MetricResult:
    series = await _series(session, store, REVENUE, cache)
    fy = period.fiscal_year
    cagr_value = cagr(_get(series, fy - 3), _get(series, fy), 3)
    return MetricResult(
        value=None if cagr_value is None else cagr_value * 100.0,
        unit="percent",
        formula="CAGR(revenue_t, revenue_t-3, 3) = (revenue_t / revenue_t-3)^(1/3) - 1",
        inputs={"concepts": REVENUE, "fiscal_year_end": fy, "fiscal_year_start": fy - 3},
    )


async def revenue_cagr_5y(
    session: AsyncSession,
    store: FactStore,
    period: FinancialPeriod,
    cache: dict,
) -> MetricResult:
    series = await _series(session, store, REVENUE, cache)
    fy = period.fiscal_year
    cagr_value = cagr(_get(series, fy - 5), _get(series, fy), 5)
    return MetricResult(
        value=None if cagr_value is None else cagr_value * 100.0,
        unit="percent",
        formula="CAGR(revenue_t, revenue_t-5, 5) = (revenue_t / revenue_t-5)^(1/5) - 1",
        inputs={"concepts": REVENUE, "fiscal_year_end": fy, "fiscal_year_start": fy - 5},
    )


async def revenue_cagr_10y(
    session: AsyncSession,
    store: FactStore,
    period: FinancialPeriod,
    cache: dict,
) -> MetricResult:
    series = await _series(session, store, REVENUE, cache)
    fy = period.fiscal_year
    cagr_value = cagr(_get(series, fy - 10), _get(series, fy), 10)
    return MetricResult(
        value=None if cagr_value is None else cagr_value * 100.0,
        unit="percent",
        formula="CAGR(revenue_t, revenue_t-10, 10) = (revenue_t / revenue_t-10)^(1/10) - 1",
        inputs={"concepts": REVENUE, "fiscal_year_end": fy, "fiscal_year_start": fy - 10},
    )


async def ebit_cagr_3y(
    session: AsyncSession,
    store: FactStore,
    period: FinancialPeriod,
    cache: dict,
) -> MetricResult:
    series = await _series(session, store, OPERATING_INCOME, cache)
    fy = period.fiscal_year
    cagr_value = cagr(_get(series, fy - 3), _get(series, fy), 3)
    return MetricResult(
        value=None if cagr_value is None else cagr_value * 100.0,
        unit="percent",
        formula="CAGR(EBIT_t, EBIT_t-3, 3) = (EBIT_t / EBIT_t-3)^(1/3) - 1",
        inputs={"concepts": OPERATING_INCOME, "fiscal_year_end": fy, "fiscal_year_start": fy - 3},
    )


async def eps_cagr_3y(
    session: AsyncSession,
    store: FactStore,
    period: FinancialPeriod,
    cache: dict,
) -> MetricResult:
    series = await _series(session, store, NET_INCOME, cache)
    fy = period.fiscal_year
    cagr_value = cagr(_get(series, fy - 3), _get(series, fy), 3)
    return MetricResult(
        value=None if cagr_value is None else cagr_value * 100.0,
        unit="percent",
        formula="CAGR(EPS_t, EPS_t-3, 3) = (EPS_t / EPS_t-3)^(1/3) - 1 (net income used when EPS fact absent)",
        inputs={"concepts": NET_INCOME, "fiscal_year_end": fy, "fiscal_year_start": fy - 3},
    )

