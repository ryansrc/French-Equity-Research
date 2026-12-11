"""Debt and financial-health metrics.

Net debt, Net debt / EBITDA, interest coverage, current / quick ratios,
Altman Z-score and Piotroski F-score. Banks/insurers: net-debt-based metrics
are not applicable (sector rule). Altman Z requires market value of equity
(price x shares outstanding) — NULL when market data is missing.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import FinancialPeriod
from app.financial_engine.config import (
    LONG_TERM_DEBT,
    SHORT_TERM_DEBT,
    CASH,
    EBITDA_DIRECT,
    OPERATING_INCOME,
    DEPRECIATION,
    CURRENT_ASSETS,
    CURRENT_LIABILITIES,
    INVENTORY,
    TOTAL_ASSETS,
    TOTAL_LIABILITIES,
    RETAINED_EARNINGS,
    REVENUE,
    SHARES_OUTSTANDING,
    INTEREST_EXPENSE,
    NET_INCOME,
    OCF,
    COST_OF_REVENUE,
)
from app.financial_engine.facts import FactStore, MetricResult
from app.financial_engine.ratios import safe_divide, safe_pct
from app.financial_engine.sector import FINANCIAL, sector_group, is_applicable


async def _ebitda(store: FactStore, period: FinancialPeriod) -> Optional[float]:
    direct = await store.value(period, EBITDA_DIRECT)
    if direct is not None:
        return direct
    ebit = await store.value(period, OPERATING_INCOME)
    dda = await store.value(period, DEPRECIATION)
    if ebit is None or dda is None:
        return None
    return ebit + dda


async def _total_debt(store: FactStore, period: FinancialPeriod) -> Optional[float]:
    lt = await store.value(period, LONG_TERM_DEBT)
    st = await store.value(period, SHORT_TERM_DEBT)
    if lt is None and st is None:
        return None
    return (lt or 0) + (st or 0)


async def net_debt(
    session: AsyncSession,
    store: FactStore,
    period: FinancialPeriod,
    sector: Optional[str] = None,
) -> MetricResult:
    if sector is not None and sector_group(sector) == FINANCIAL:
        return MetricResult(
            value=None,
            unit="eur",
            formula="Net debt = total debt - cash",
            inputs={"note": "not applicable to banks/insurers"},
        )
    debt = await _total_debt(store, period)
    cash = await store.value(period, CASH)
    if debt is None and cash is None:
        return MetricResult(value=None, unit="eur", formula="Net debt = total debt - cash")
    value = None
    if debt is not None or cash is not None:
        value = (debt or 0) - (cash or 0)
    return MetricResult(
        value=value,
        unit="eur",
        formula="Net debt = total debt - cash (missing debt component treated as 0)",
        inputs={"debt_concepts": LONG_TERM_DEBT, "st_debt_concepts": SHORT_TERM_DEBT, "cash_concepts": CASH},
    )


async def net_debt_ebitda(
    session: AsyncSession,
    store: FactStore,
    period: FinancialPeriod,
    sector: Optional[str] = None,
) -> MetricResult:
    if sector is not None and sector_group(sector) == FINANCIAL:
        return MetricResult(
            value=None,
            unit="ratio",
            formula="Net debt / EBITDA",
            inputs={"note": "not applicable to banks/insurers"},
        )
    nd = await net_debt(session, store, period, sector)
    ebitda = await _ebitda(store, period)
    return MetricResult(
        value=safe_divide(nd.value, ebitda),
        unit="ratio",
        formula="Net debt / EBITDA",
        inputs={"net_debt": nd.value, "ebitda": ebitda},
    )


async def interest_coverage(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    ebit = await store.value(period, OPERATING_INCOME)
    interest = await store.value(period, INTEREST_EXPENSE)
    return MetricResult(
        value=safe_divide(ebit, interest),
        unit="ratio",
        formula="Interest coverage = EBIT / interest expense",
        inputs={"ebit_concepts": OPERATING_INCOME, "interest_concepts": INTEREST_EXPENSE},
    )


async def current_ratio(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    ca = await store.value(period, CURRENT_ASSETS)
    cl = await store.value(period, CURRENT_LIABILITIES)
    return MetricResult(
        value=safe_divide(ca, cl),
        unit="ratio",
        formula="Current ratio = current assets / current liabilities",
        inputs={"ca_concepts": CURRENT_ASSETS, "cl_concepts": CURRENT_LIABILITIES},
    )


async def quick_ratio(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    ca = await store.value(period, CURRENT_ASSETS)
    cl = await store.value(period, CURRENT_LIABILITIES)
    inv = await store.value(period, INVENTORY)
    if ca is None or cl is None:
        return MetricResult(
            value=None,
            unit="ratio",
            formula="Quick ratio = (current assets - inventory) / current liabilities",
        )
    numerator = ca - (inv or 0)
    return MetricResult(
        value=safe_divide(numerator, cl),
        unit="ratio",
        formula="Quick ratio = (current assets - inventory) / current liabilities",
        inputs={"ca_concepts": CURRENT_ASSETS, "cl_concepts": CURRENT_LIABILITIES, "inventory_concepts": INVENTORY},
    )


async def altman_z(
    session: AsyncSession,
    store: FactStore,
    period: FinancialPeriod,
    market_cap: Optional[float] = None,
) -> MetricResult:
    """Altman Z-score (original 1968 manufacturing model).

    Z = 1.2*(WC/TA) + 1.4*(RE/TA) + 3.3*(EBIT/TA) + 0.6*(MVE/TL) + 1.0*(Sales/TA)
    NULL when any component is missing.
    """
    assets = await store.value(period, TOTAL_ASSETS)
    ca = await store.value(period, CURRENT_ASSETS)
    cl = await store.value(period, CURRENT_LIABILITIES)
    re_ = await store.value(period, RETAINED_EARNINGS)
    ebit = await store.value(period, OPERATING_INCOME)
    tl = await store.value(period, TOTAL_LIABILITIES)
    sales = await store.value(period, REVENUE)
    missing = []
    for name, v in (
        ("assets", assets), ("working_capital", None if ca is None or cl is None else ca - cl),
        ("retained_earnings", re_), ("ebit", ebit), ("liabilities", tl),
        ("sales", sales),
    ):
        if v is None:
            missing.append(name)
    if market_cap is None:
        missing.append("market_cap")
    if assets is None or assets == 0:
        missing.append("assets")
    if missing:
        return MetricResult(
            value=None,
            unit="ratio",
            formula="Z = 1.2*WC/TA + 1.4*RE/TA + 3.3*EBIT/TA + 0.6*MVE/TL + 1.0*Sales/TA",
            inputs={"missing": missing},
        )
    wc = ca - cl
    z = (
        1.2 * wc / assets
        + 1.4 * re_ / assets
        + 3.3 * ebit / assets
        + 0.6 * market_cap / tl
        + 1.0 * sales / assets
    )
    return MetricResult(
        value=z,
        unit="ratio",
        formula="Z = 1.2*WC/TA + 1.4*RE/TA + 3.3*EBIT/TA + 0.6*MVE/TL + 1.0*Sales/TA",
        inputs={
            "working_capital": wc,
            "retained_earnings": re_,
            "ebit": ebit,
            "market_value_equity": market_cap,
            "total_liabilities": tl,
            "sales": sales,
            "total_assets": assets,
        },
    )


async def piotroski_f(
    session: AsyncSession,
    store: FactStore,
    period: FinancialPeriod,
    prior_period: Optional[FinancialPeriod],
) -> MetricResult:
    """Piotroski F-score (0-9).

    Nine criteria, each worth 1 point. Missing inputs for a criterion count
    as 0 (conservative); documented per criterion below.
    """
    fy = period.fiscal_year

    async def val(per: Optional[FinancialPeriod], concepts: list[str]) -> Optional[float]:
        if per is None:
            return None
        return await store.value(per, concepts)

    # Gather current-year inputs
    ni_t = await val(period, NET_INCOME)
    assets_t = await val(period, TOTAL_ASSETS)
    ocf_t = await val(period, OCF)
    debt_t = await _total_debt(store, period)
    ca_t = await val(period, CURRENT_ASSETS)
    cl_t = await val(period, CURRENT_LIABILITIES)
    cogs_t = await val(period, COST_OF_REVENUE)
    sales_t = await val(period, REVENUE)
    shares_t = await val(period, SHARES_OUTSTANDING)

    # Prior-year inputs
    ni_tm1 = await val(prior_period, NET_INCOME)
    assets_tm1 = await val(prior_period, TOTAL_ASSETS)
    debt_tm1 = await _total_debt(store, prior_period) if prior_period else None
    ca_tm1 = await val(prior_period, CURRENT_ASSETS)
    cl_tm1 = await val(prior_period, CURRENT_LIABILITIES)
    cogs_tm1 = await val(prior_period, COST_OF_REVENUE)
    sales_tm1 = await val(prior_period, REVENUE)
    shares_tm1 = await val(prior_period, SHARES_OUTSTANDING)

    def b(cond: Optional[bool]) -> int:
        return 1 if cond is True else 0

    criteria = []
    # 1. ROA > 0
    c1 = None
    if ni_t is not None and assets_t not in (None, 0):
        c1 = (ni_t / assets_t) > 0
    criteria.append(("roa_positive", b(c1)))
    # 2. CFO > 0
    c2 = ocf_t > 0 if ocf_t is not None else None
    criteria.append(("cfo_positive", b(c2)))
    # 3. Delta ROA > 0
    c3 = None
    if ni_t is not None and assets_t not in (None, 0) and ni_tm1 is not None and assets_tm1 not in (None, 0):
        c3 = (ni_t / assets_t) > (ni_tm1 / assets_tm1)
    criteria.append(("roa_improving", b(c3)))
    # 4. CFO > ROA (accruals): CFO/TA > NI/TA
    c4 = None
    if ocf_t is not None and assets_t not in (None, 0) and ni_t is not None:
        c4 = (ocf_t / assets_t) > (ni_t / assets_t)
    criteria.append(("cfo_above_roa", b(c4)))
    # 5. Delta leverage <= 0
    c5 = None
    if debt_t is not None and assets_t not in (None, 0) and debt_tm1 is not None and assets_tm1 not in (None, 0):
        c5 = (debt_t / assets_t) <= (debt_tm1 / assets_tm1)
    criteria.append(("leverage_decreasing", b(c5)))
    # 6. Delta liquidity > 0
    c6 = None
    if ca_t is not None and cl_t not in (None, 0) and ca_tm1 is not None and cl_tm1 not in (None, 0):
        c6 = (ca_t / cl_t) > (ca_tm1 / cl_tm1)
    criteria.append(("liquidity_improving", b(c6)))
    # 7. Delta shares <= 0 (no dilution)
    c7 = None
    if shares_t is not None and shares_tm1 is not None:
        c7 = shares_t <= shares_tm1
    criteria.append(("no_share_dilution", b(c7)))
    # 8. Delta gross margin > 0
    c8 = None
    if sales_t not in (None, 0) and cogs_t is not None and sales_tm1 not in (None, 0) and cogs_tm1 is not None:
        c8 = ((sales_t - cogs_t) / sales_t) > ((sales_tm1 - cogs_tm1) / sales_tm1)
    criteria.append(("margin_improving", b(c8)))
    # 9. Delta asset turnover > 0
    c9 = None
    if sales_t is not None and assets_t not in (None, 0) and sales_tm1 is not None and assets_tm1 not in (None, 0):
        c9 = (sales_t / assets_t) > (sales_tm1 / assets_tm1)
    criteria.append(("turnover_improving", b(c9)))

    score = sum(v for _, v in criteria)
    # If no prior year and no current-year data at all, the score is undefined.
    has_any = any(
        v is not None
        for v in (ni_t, assets_t, ocf_t, debt_t, ca_t, cl_t, cogs_t, sales_t, shares_t)
    )
    if not has_any and prior_period is None:
        return MetricResult(value=None, unit="score", formula="Piotroski F-score (0-9)", inputs={"criteria": {}})
    return MetricResult(
        value=float(score),
        unit="score",
        formula="Piotroski F-score = sum of 9 binary criteria (missing input => criterion fails)",
        inputs={"criteria": {name: v for name, v in criteria}},
    )
