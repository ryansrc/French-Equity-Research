"""Cash-flow metrics.

OCF, CapEx, FCF = OCF - CapEx, FCF margin and FCF conversion (FCF / net
income). CapEx facts are stored as cash outflows (negative); the engine
returns them as positive amounts. FCF conversion is NULL when net income is
missing or zero (conversion relative to a loss is not meaningful).
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import FinancialPeriod
from app.financial_engine.config import OCF, CAPEX, NET_INCOME, REVENUE
from app.financial_engine.facts import FactStore, MetricResult
from app.financial_engine.ratios import safe_divide, safe_pct


async def ocf(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    value = await store.value(period, OCF)
    return MetricResult(
        value=value,
        unit="eur",
        formula="OCF = net cash provided by (used in) operating activities",
        inputs={"concepts": OCF},
    )


async def capex(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    value = await store.value(period, CAPEX)
    if value is not None:
        value = abs(value)
    return MetricResult(
        value=value,
        unit="eur",
        formula="CapEx = |payments to acquire property, plant and equipment|",
        inputs={"concepts": CAPEX},
    )


async def fcf(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    ocf_v = await store.value(period, OCF)
    capex_v = await store.value(period, CAPEX)
    if capex_v is not None:
        capex_v = abs(capex_v)
    value = None
    if ocf_v is not None and capex_v is not None:
        value = ocf_v - capex_v
    return MetricResult(
        value=value,
        unit="eur",
        formula="FCF = OCF - CapEx",
        inputs={"concepts": OCF, "capex_concepts": CAPEX},
    )


async def fcf_margin(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    ocf_v = await store.value(period, OCF)
    capex_v = await store.value(period, CAPEX)
    if capex_v is not None:
        capex_v = abs(capex_v)
    fcf_v = None
    if ocf_v is not None and capex_v is not None:
        fcf_v = ocf_v - capex_v
    revenue = await store.value(period, REVENUE)
    return MetricResult(
        value=safe_pct(fcf_v, revenue),
        unit="percent",
        formula="FCF margin = FCF / revenue",
        inputs={"concepts": OCF, "capex_concepts": CAPEX, "revenue_concepts": REVENUE},
    )


async def fcf_conversion(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    ocf_v = await store.value(period, OCF)
    capex_v = await store.value(period, CAPEX)
    if capex_v is not None:
        capex_v = abs(capex_v)
    fcf_v = None
    if ocf_v is not None and capex_v is not None:
        fcf_v = ocf_v - capex_v
    ni = await store.value(period, NET_INCOME)
    return MetricResult(
        value=safe_divide(fcf_v, ni),
        unit="ratio",
        formula="FCF conversion = FCF / net income",
        inputs={"concepts": OCF, "capex_concepts": CAPEX, "net_income_concepts": NET_INCOME},
    )


async def fcf_series(
    session: AsyncSession,
    store: FactStore,
    cache: dict,
) -> dict[int, float]:
    """FCF per fiscal_year (OCF - CapEx), for growth computations."""
    ocf_series = await _series(session, store, OCF, cache)
    capex_series = await _series(session, store, CAPEX, cache)
    result: dict[int, float] = {}
    for fy, ocf_v in ocf_series.items():
        capex_v = capex_series.get(fy)
        if capex_v is None:
            continue
        result[fy] = ocf_v - abs(capex_v)
    return result


async def _series(
    session: AsyncSession,
    store: FactStore,
    concepts: list[str],
    cache: dict,
) -> dict[int, float]:
    key = tuple(concepts)
    if key not in cache:
        cache[key] = await store.fy_series(concepts)
    return cache[key]


async def fcf_cagr_3y(
    session: AsyncSession,
    store: FactStore,
    period: FinancialPeriod,
    cache: dict,
) -> MetricResult:
    from app.financial_engine.ratios import cagr

    series = await fcf_series(session, store, cache)
    fy = period.fiscal_year
    cagr_value = cagr(series.get(fy - 3), series.get(fy), 3) if fy is not None else None
    return MetricResult(
        value=None if cagr_value is None else cagr_value * 100.0,
        unit="percent",
        formula="CAGR(FCF_t, FCF_t-3, 3) = (FCF_t / FCF_t-3)^(1/3) - 1",
        inputs={
            "concepts": OCF,
            "capex_concepts": CAPEX,
            "fiscal_year_end": fy,
            "fiscal_year_start": fy - 3,
        },
    )
