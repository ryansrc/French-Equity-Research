"""Profitability metrics.

Gross / EBITDA / EBIT / net margins, ROE, ROA and ROIC. Margins are
NULL when revenue is missing or zero. ROIC uses NOPAT / (equity + net debt);
without a tax fact, NOPAT = EBIT (un-taxed, recorded in inputs). ROIC is not
applicable to banks/insurers (sector rule).
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import FinancialPeriod
from app.financial_engine.config import (
    REVENUE,
    COST_OF_REVENUE,
    OPERATING_INCOME,
    DEPRECIATION,
    EBITDA_DIRECT,
    NET_INCOME,
    TOTAL_ASSETS,
    TOTAL_EQUITY,
    CASH,
    LONG_TERM_DEBT,
    SHORT_TERM_DEBT,
)
from app.financial_engine.facts import FactStore, MetricResult
from app.financial_engine.ratios import safe_divide, safe_pct
from app.financial_engine.sector import FINANCIAL, sector_group


async def _ebitda(
    store: FactStore, period: FinancialPeriod
) -> Optional[float]:
    direct = await store.value(period, EBITDA_DIRECT)
    if direct is not None:
        return direct
    ebit = await store.value(period, OPERATING_INCOME)
    dda = await store.value(period, DEPRECIATION)
    if ebit is None or dda is None:
        return None
    return ebit + dda


async def gross_margin(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    revenue = await store.value(period, REVENUE)
    cogs = await store.value(period, COST_OF_REVENUE)
    value = None
    if revenue is not None and revenue != 0 and cogs is not None:
        value = (revenue - cogs) / revenue * 100.0
    return MetricResult(
        value=value,
        unit="percent",
        formula="Gross margin = (revenue - COGS) / revenue",
        inputs={"revenue_concepts": REVENUE, "cogs_concepts": COST_OF_REVENUE},
    )


async def ebitda_margin(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    revenue = await store.value(period, REVENUE)
    ebitda = await _ebitda(store, period)
    return MetricResult(
        value=safe_pct(ebitda, revenue),
        unit="percent",
        formula="EBITDA margin = EBITDA / revenue; EBITDA = direct fact or EBIT + D&A",
        inputs={
            "revenue_concepts": REVENUE,
            "ebitda_concepts": EBITDA_DIRECT,
            "ebit_concepts": OPERATING_INCOME,
            "dda_concepts": DEPRECIATION,
        },
    )


async def ebit_margin(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    revenue = await store.value(period, REVENUE)
    ebit = await store.value(period, OPERATING_INCOME)
    return MetricResult(
        value=safe_pct(ebit, revenue),
        unit="percent",
        formula="EBIT margin = EBIT / revenue",
        inputs={"revenue_concepts": REVENUE, "ebit_concepts": OPERATING_INCOME},
    )


async def net_margin(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    revenue = await store.value(period, REVENUE)
    ni = await store.value(period, NET_INCOME)
    return MetricResult(
        value=safe_pct(ni, revenue),
        unit="percent",
        formula="Net margin = net income / revenue",
        inputs={"revenue_concepts": REVENUE, "net_income_concepts": NET_INCOME},
    )


async def roe(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    ni = await store.value(period, NET_INCOME)
    equity = await store.value(period, TOTAL_EQUITY)
    return MetricResult(
        value=safe_pct(ni, equity),
        unit="percent",
        formula="ROE = net income / total equity",
        inputs={"net_income_concepts": NET_INCOME, "equity_concepts": TOTAL_EQUITY},
    )


async def roa(
    session: AsyncSession, store: FactStore, period: FinancialPeriod
) -> MetricResult:
    ni = await store.value(period, NET_INCOME)
    assets = await store.value(period, TOTAL_ASSETS)
    return MetricResult(
        value=safe_pct(ni, assets),
        unit="percent",
        formula="ROA = net income / total assets",
        inputs={"net_income_concepts": NET_INCOME, "assets_concepts": TOTAL_ASSETS},
    )


async def roic(
    session: AsyncSession,
    store: FactStore,
    period: FinancialPeriod,
    sector: Optional[str] = None,
) -> MetricResult:
    if sector is not None and sector_group(sector) == FINANCIAL:
        return MetricResult(
            value=None,
            unit="percent",
            formula="ROIC = NOPAT / invested capital",
            inputs={"note": "not applicable to banks/insurers"},
        )
    ebit = await store.value(period, OPERATING_INCOME)
    if ebit is None:
        return MetricResult(
            value=None,
            unit="percent",
            formula="ROIC = NOPAT / invested capital",
            inputs={"missing": "EBIT"},
        )
    nopat = ebit  # no tax fact available: NOPAT = EBIT (un-taxed)
    equity = await store.value(period, TOTAL_EQUITY)
    debt = None
    lt = await store.value(period, LONG_TERM_DEBT)
    st = await store.value(period, SHORT_TERM_DEBT)
    if lt is not None or st is not None:
        debt = (lt or 0) + (st or 0)
    cash = await store.value(period, CASH)
    net_debt = None
    if debt is not None and cash is not None:
        net_debt = debt - cash
    invested_capital = None
    if equity is not None and net_debt is not None:
        invested_capital = equity + net_debt
    value = safe_pct(nopat, invested_capital)
    if value is not None and invested_capital is not None and invested_capital <= 0:
        value = None
    return MetricResult(
        value=value,
        unit="percent",
        formula="ROIC = NOPAT / (equity + net debt); NOPAT = EBIT (no tax fact)",
        inputs={
            "ebit_concepts": OPERATING_INCOME,
            "equity_concepts": TOTAL_EQUITY,
            "debt_concepts": LONG_TERM_DEBT,
            "st_debt_concepts": SHORT_TERM_DEBT,
            "cash_concepts": CASH,
        },
    )
