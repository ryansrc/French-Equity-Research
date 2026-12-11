"""Valuation multiples.

P/E, P/B, EV/EBITDA, EV/EBIT, EV/Sales, FCF yield and dividend yield.
All are NULL when the share price is missing (no security / no price history),
and EV-based multiples are NULL for banks/insurers (sector rule). P/E is NULL
for non-positive earnings; P/B is NULL for non-positive book value.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DailyPrice, Security
from app.financial_engine.config import (
    NET_INCOME,
    EPS_DILUTED,
    EPS_BASIC,
    SHARES_OUTSTANDING,
    TOTAL_EQUITY,
    OPERATING_INCOME,
    REVENUE,
    DIVIDENDS_PER_SHARE,
    DIVIDENDS_PAID,
)
from app.financial_engine.facts import FactStore, MetricResult, num
from app.financial_engine.ratios import safe_divide, safe_pct
from app.financial_engine.health import net_debt, _ebitda
from app.financial_engine.sector import FINANCIAL, sector_group
from app.financial_engine.cashflow import fcf as fcf_metric


@dataclass
class MarketContext:
    """Market data snapshot for one company.

    last_close: latest daily close (adjusted close preferred).
    shares_outstanding: latest shares-outstanding fact on the latest period.
    market_cap: last_close * shares_outstanding.
    net_debt / enterprise_value: for the period being computed.
    """

    security_id: Optional[object] = None
    last_close: Optional[float] = None
    last_price_date: Optional[object] = None
    shares_outstanding: Optional[float] = None
    market_cap: Optional[float] = None
    net_debt: Optional[float] = None
    enterprise_value: Optional[float] = None


async def market_context(
    session: AsyncSession,
    store: FactStore,
    period,
    sector: Optional[str] = None,
) -> MarketContext:
    stmt = select(Security.id).where(Security.company_id == store.company_id).limit(1)
    security_id = (await session.execute(stmt)).scalar_one_or_none()
    ctx = MarketContext(security_id=security_id)
    if security_id is None:
        return ctx

    price_row = (
        await session.execute(
            select(DailyPrice.adjusted_close, DailyPrice.close, DailyPrice.date)
            .where(DailyPrice.security_id == security_id)
            .order_by(desc(DailyPrice.date))
            .limit(1)
        )
    ).first()
    close = None
    if price_row is not None:
        close = num(price_row[0] if price_row[0] is not None else price_row[1])
        ctx.last_price_date = price_row[2]
    ctx.last_close = close

    shares = None
    latest = await store.latest_period()
    if latest is not None:
        shares = await store.value(latest, SHARES_OUTSTANDING)
    ctx.shares_outstanding = shares
    if close is not None and shares not in (None, 0):
        ctx.market_cap = close * shares

    nd = await net_debt(session, store, period, sector)
    ctx.net_debt = nd.value
    if ctx.market_cap is not None and ctx.net_debt is not None:
        ctx.enterprise_value = ctx.market_cap + ctx.net_debt
    return ctx


async def _eps(store: FactStore, period) -> Optional[float]:
    diluted = await store.value(period, EPS_DILUTED)
    if diluted is not None:
        return diluted
    return await store.value(period, EPS_BASIC)


async def pe(
    session: AsyncSession,
    store: FactStore,
    period,
    ctx: MarketContext,
) -> MetricResult:
    eps = await _eps(store, period)
    price = ctx.last_close
    value = None
    if price is not None and eps is not None and eps > 0:
        value = price / eps
    return MetricResult(
        value=value,
        unit="ratio",
        formula="P/E = share price / diluted EPS (basic EPS if diluted absent)",
        inputs={"price": price, "eps": eps},
    )


async def pb(
    session: AsyncSession,
    store: FactStore,
    period,
    ctx: MarketContext,
) -> MetricResult:
    equity = await store.value(period, TOTAL_EQUITY)
    shares = ctx.shares_outstanding
    price = ctx.last_close
    bvps = None
    if equity is not None and shares not in (None, 0):
        bvps = equity / shares
    value = None
    if price is not None and bvps is not None and bvps > 0:
        value = price / bvps
    return MetricResult(
        value=value,
        unit="ratio",
        formula="P/B = share price / book value per share (equity / shares outstanding)",
        inputs={"price": price, "equity": equity, "shares": shares, "bvps": bvps},
    )


async def ev_ebitda(
    session: AsyncSession,
    store: FactStore,
    period,
    ctx: MarketContext,
    sector: Optional[str] = None,
) -> MetricResult:
    if sector is not None and sector_group(sector) == FINANCIAL:
        return MetricResult(
            value=None,
            unit="ratio",
            formula="EV / EBITDA",
            inputs={"note": "not applicable to banks/insurers"},
        )
    ev = ctx.enterprise_value
    ebitda = await _ebitda(store, period)
    value = None
    if ev is not None and ebitda is not None and ebitda > 0:
        value = ev / ebitda
    return MetricResult(
        value=value,
        unit="ratio",
        formula="EV / EBITDA",
        inputs={"enterprise_value": ev, "ebitda": ebitda},
    )


async def ev_ebit(
    session: AsyncSession,
    store: FactStore,
    period,
    ctx: MarketContext,
    sector: Optional[str] = None,
) -> MetricResult:
    if sector is not None and sector_group(sector) == FINANCIAL:
        return MetricResult(
            value=None,
            unit="ratio",
            formula="EV / EBIT",
            inputs={"note": "not applicable to banks/insurers"},
        )
    ev = ctx.enterprise_value
    ebit = await store.value(period, OPERATING_INCOME)
    value = None
    if ev is not None and ebit is not None and ebit > 0:
        value = ev / ebit
    return MetricResult(
        value=value,
        unit="ratio",
        formula="EV / EBIT",
        inputs={"enterprise_value": ev, "ebit": ebit},
    )


async def ev_sales(
    session: AsyncSession,
    store: FactStore,
    period,
    ctx: MarketContext,
    sector: Optional[str] = None,
) -> MetricResult:
    if sector is not None and sector_group(sector) == FINANCIAL:
        return MetricResult(
            value=None,
            unit="ratio",
            formula="EV / Sales",
            inputs={"note": "not applicable to banks/insurers"},
        )
    ev = ctx.enterprise_value
    revenue = await store.value(period, REVENUE)
    value = None
    if ev is not None and revenue is not None and revenue > 0:
        value = ev / revenue
    return MetricResult(
        value=value,
        unit="ratio",
        formula="EV / Sales",
        inputs={"enterprise_value": ev, "revenue": revenue},
    )


async def fcf_yield(
    session: AsyncSession,
    store: FactStore,
    period,
    ctx: MarketContext,
) -> MetricResult:
    fcf_v = (await fcf_metric(session, store, period)).value
    mc = ctx.market_cap
    return MetricResult(
        value=safe_pct(fcf_v, mc),
        unit="percent",
        formula="FCF yield = FCF / market capitalisation",
        inputs={"fcf": fcf_v, "market_cap": mc},
    )


async def dividend_yield(
    session: AsyncSession,
    store: FactStore,
    period,
    ctx: MarketContext,
) -> MetricResult:
    dps = await store.value(period, DIVIDENDS_PER_SHARE)
    if dps is None:
        paid = await store.value(period, DIVIDENDS_PAID)
        shares = ctx.shares_outstanding
        if paid is not None and shares not in (None, 0):
            dps = paid / shares
    price = ctx.last_close
    return MetricResult(
        value=safe_pct(dps, price),
        unit="percent",
        formula="Dividend yield = dividends per share / share price",
        inputs={"dps": dps, "price": price},
    )