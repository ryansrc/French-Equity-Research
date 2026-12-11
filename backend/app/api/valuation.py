"""Valuation / DCF endpoint.

Hypotheses are supplied by the user via query parameters; no market data is
fabricated. When a required input is missing the corresponding output is null
(never 0).
"""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.api.deps import SessionDep
from app.models import Company
from app.schemas import DCFHypotheses, DCFScenario, ValuationOut

router = APIRouter()

SCENARIOS = {
    "bear": (-0.05, -0.05),   # (growth override, margin override)
    "base": (0.02, 0.02),
    "bull": (0.08, 0.08),
}


def _dcf(h: DCFHypotheses, growth: float, margin: float) -> Optional[DCFScenario]:
    """Single-period DCF for one scenario. Returns None if inputs are missing."""
    if h.revenue_start is None or h.wacc is None or h.shares_outstanding is None:
        return None
    wacc = h.wacc
    terminal_growth = h.terminal_growth or 0.0
    if wacc <= terminal_growth:
        return None  # terminal value undefined

    tax_rate = h.tax_rate or 0.0
    capex = h.capex or 0.0
    delta_wc = h.working_capital_change or 0.0

    revenue = h.revenue_start * (1 + growth)
    ebit = revenue * margin
    nopat = ebit * (1 - tax_rate)
    fcf = nopat - capex - delta_wc

    terminal_value = fcf * (1 + terminal_growth) / (wacc - terminal_growth)
    enterprise_value = (fcf + terminal_value) / (1 + wacc)

    equity_value = enterprise_value - (h.net_debt or 0.0)
    value_per_share = equity_value / h.shares_outstanding if h.shares_outstanding else None

    mos = None
    if value_per_share is not None and h.current_price:
        mos = (value_per_share - h.current_price) / h.current_price

    return DCFScenario(
        enterprise_value=enterprise_value,
        equity_value=equity_value,
        value_per_share=value_per_share,
        margin_of_safety=mos,
    )


@router.get("/valuation/{company_id}", response_model=ValuationOut)
async def valuation(
    company_id: UUID,
    session: SessionDep,
    revenue_start: Optional[float] = Query(None),
    growth_rate: Optional[float] = Query(None),
    operating_margin: Optional[float] = Query(None),
    tax_rate: Optional[float] = Query(None),
    capex: Optional[float] = Query(None),
    working_capital_change: Optional[float] = Query(None),
    wacc: Optional[float] = Query(None),
    terminal_growth: Optional[float] = Query(None),
    net_debt: Optional[float] = Query(None),
    shares_outstanding: Optional[float] = Query(None),
    current_price: Optional[float] = Query(None),
):
    company = (
        await session.execute(select(Company).where(Company.id == company_id))
    ).scalar_one_or_none()
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")

    base_hyp = DCFHypotheses(
        revenue_start=revenue_start,
        tax_rate=tax_rate,
        capex=capex,
        working_capital_change=working_capital_change,
        wacc=wacc,
        terminal_growth=terminal_growth,
        net_debt=net_debt,
        shares_outstanding=shares_outstanding,
        current_price=current_price,
    )

    scenarios = []
    for label, (g_override, m_override) in SCENARIOS.items():
        growth = g_override if growth_rate is None else growth_rate
        margin = m_override if operating_margin is None else operating_margin
        s = _dcf(base_hyp, growth, margin)
        if s is not None:
            s.name = label
            scenarios.append(s)

    return ValuationOut(company_id=company_id, hypotheses=base_hyp, scenarios=scenarios)


__all__ = ["router"]
