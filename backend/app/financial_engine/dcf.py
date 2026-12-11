"""Discounted cash-flow model (bear / base / bull).

Two-stage Gordon-growth DCF: an explicit 5-year free-cash-flow projection
followed by a terminal value. All inputs are optional; when a required input
is missing the whole scenario is NULL (never invented).

Projection (per year t = 1..5):
  revenue_t = revenue_start * (1 + g)^t
  EBIT_t    = revenue_t * margin
  NOPAT_t   = EBIT_t * (1 - tax_rate)
  FCF_t     = NOPAT_t - capex - delta_working_capital

Terminal value = FCF_5 * (1 + g_term) / (wacc - g_term), requiring wacc > g_term.
EV = sum(FCF_t / (1 + wacc)^t) + TV / (1 + wacc)^5
Equity value = EV - net debt
Value per share = equity value / shares outstanding
Margin of safety = value per share / current price - 1

Scenarios: bear = base growth - 5pp and base margin - 5pp; bull = +5pp each.
Margins are clamped at 0%, growth at -90%.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.financial_engine.config import EngineConfig
from app.financial_engine.ratios import finite

PROJECTION_YEARS = 5


@dataclass
class DCFHypotheses:
    revenue_start: Optional[float] = None
    growth_rate: Optional[float] = None
    operating_margin: Optional[float] = None
    tax_rate: Optional[float] = None
    capex: Optional[float] = None
    working_capital_change: Optional[float] = None
    wacc: Optional[float] = None
    terminal_growth: Optional[float] = None
    net_debt: Optional[float] = None
    shares_outstanding: Optional[float] = None
    current_price: Optional[float] = None


@dataclass
class DCFScenarioResult:
    name: str
    enterprise_value: Optional[float] = None
    equity_value: Optional[float] = None
    value_per_share: Optional[float] = None
    margin_of_safety: Optional[float] = None


def _clamp_margin(value: Optional[float]) -> Optional[float]:
    if value is None:
        return None
    return max(0.0, value)


def _clamp_growth(value: Optional[float]) -> Optional[float]:
    if value is None:
        return None
    return max(-0.9, value)


def _project_fcf(
    revenue_start: float,
    growth: float,
    margin: float,
    tax_rate: float,
    capex: float,
    delta_wc: float,
    years: int,
) -> list[float]:
    fcf = []
    revenue = revenue_start
    for _ in range(years):
        revenue = revenue * (1.0 + growth)
        ebit = revenue * margin
        nopat = ebit * (1.0 - tax_rate)
        fcf.append(nopat - capex - delta_wc)
    return fcf


def _scenario(
    name: str,
    h: DCFHypotheses,
    growth: float,
    margin: float,
    config: EngineConfig,
) -> Optional[DCFScenarioResult]:
    if h.revenue_start is None or h.wacc is None or h.shares_outstanding is None:
        return None
    if h.shares_outstanding == 0:
        return None
    tax_rate = h.tax_rate or 0.0
    capex = h.capex or 0.0
    delta_wc = h.working_capital_change or 0.0
    terminal_growth = h.terminal_growth or 0.0
    wacc = h.wacc
    if wacc <= terminal_growth:
        return None  # terminal value undefined

    years = config.projection_years
    fcfs = _project_fcf(
        h.revenue_start, growth, margin, tax_rate, capex, delta_wc, years
    )
    discount = [(1.0 + wacc) ** t for t in range(1, years + 1)]
    ev = sum(f / d for f, d in zip(fcfs, discount))
    terminal_value = fcfs[-1] * (1.0 + terminal_growth) / (wacc - terminal_growth)
    ev += terminal_value / discount[-1]

    net_debt = h.net_debt or 0.0
    equity_value = ev - net_debt
    value_per_share = equity_value / h.shares_outstanding

    mos = None
    if h.current_price not in (None, 0) and value_per_share is not None:
        mos = value_per_share / h.current_price - 1.0

    return DCFScenarioResult(
        name=name,
        enterprise_value=finite(ev),
        equity_value=finite(equity_value),
        value_per_share=finite(value_per_share),
        margin_of_safety=finite(mos),
    )


def dcf_valuation(
    h: DCFHypotheses,
    config: Optional[EngineConfig] = None,
) -> dict[str, Optional[DCFScenarioResult]]:
    """Return bear / base / bull scenario results (each may be None)."""
    config = config or EngineConfig()
    g = _clamp_growth(h.growth_rate)
    m = _clamp_margin(h.operating_margin)
    scenarios = {
        "bear": _scenario(
            "bear",
            h,
            _clamp_growth((g or 0.0) + config.dcf_bear_adjustment[0]),
            _clamp_margin((m or 0.0) + config.dcf_bear_adjustment[1]),
            config,
        ),
        "base": _scenario("base", h, g or 0.0, m or 0.0, config),
        "bull": _scenario(
            "bull",
            h,
            _clamp_growth((g or 0.0) + config.dcf_bull_adjustment[0]),
            _clamp_margin((m or 0.0) + config.dcf_bull_adjustment[1]),
            config,
        ),
    }
    return scenarios
