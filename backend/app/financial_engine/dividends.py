"""Dividend metrics.

Dividend payout ratio = dividends / net income (DPS/EPS when per-share facts
are present, total dividends paid / net income otherwise). NULL when net
income is missing or non-positive (a payout ratio on a loss is not
meaningful). Dividend yield lives in the valuation module (it needs the
share price).
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.financial_engine.config import NET_INCOME, DIVIDENDS_PER_SHARE, EPS_DILUTED, EPS_BASIC, DIVIDENDS_PAID, SHARES_OUTSTANDING
from app.financial_engine.facts import FactStore, MetricResult
from app.financial_engine.ratios import safe_divide


async def dividend_payout(
    session: AsyncSession,
    store: FactStore,
    period,
) -> MetricResult:
    ni = await store.value(period, NET_INCOME)
    paid = await store.value(period, DIVIDENDS_PAID)
    dps = await store.value(period, DIVIDENDS_PER_SHARE)
    eps = await store.value(period, EPS_DILUTED)
    if eps is None:
        eps = await store.value(period, EPS_BASIC)
    paid = await store.value(period, DIVIDENDS_PAID)
    value = None
    if dps is not None and eps is not None and eps > 0:
        value = dps / eps * 100.0
    elif paid is not None and ni is not None and ni > 0:
        value = paid / ni * 100.0
    return MetricResult(
        value=value,
        unit="percent",
        formula="Dividend payout = dividends / net income (DPS / EPS when per-share facts exist)",
        inputs={"net_income": ni, "dividends_paid": paid, "dps": dps, "eps": eps},
    )
