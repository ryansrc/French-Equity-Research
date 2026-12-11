"""Composite scores: Quality / Financial Health / Valuation, each 0..100.

Method (documented):
* Each component metric is mapped to a 0..100 sub-score through a linear
  band (config.Band): e.g. ROE of 0% -> 0, 15% -> 100, clamped outside.
  Valuation multiples are inverted (lower = better).
* The score is the weight-weighted average of the sub-scores that have
  data; weights of missing metrics are redistributed over the remaining ones
  (prorating). If no component is available, the score is NULL.
* Sector normalization: bands and weights differ by sector group
  (industrial / financial / reit) — see config.py. Banks/insurers drop
  leverage and EV-based components; REITs keep the industrial set.

Bands are calibration parameters, not research conclusions: tune them in
config.py without touching the scoring code.
"""

from __future__ import annotations

from typing import Optional

from app.financial_engine.config import (
    band_for,
    band_score,
    weights_for,
    INDUSTRIAL,
    FINANCIAL,
    REIT,
    sector_group,
)


def _weighted(
    values: dict[str, Optional[float]],
    weights: dict[str, int],
    sector_group_name: str,
) -> Optional[float]:
    total_weight = 0
    weighted_sum = 0.0
    for name, weight in weights.items():
        band = band_for(sector_group_name, name)
        if band is None:
            continue
        sub = band_score(values.get(name), band)
        if sub is None:
            continue
        weighted_sum += sub * weight
        total_weight += weight
    if total_weight == 0:
        return None
    return weighted_sum / total_weight


def quality_score(
    metrics: dict[str, Optional[float]], sector: Optional[str]
) -> Optional[float]:
    """Quality/100: profitability and cash-flow conversion.

    Industrial weights: roic 30, roe 20, net_margin 15, ebitda_margin 15,
    fcf_conversion 20. Financials: roe 40, roa 30, net_margin 30 (ROIC and
    FCF-based metrics are not meaningful for banks/insurers).
    """
    group = sector_group(sector)
    return _weighted(metrics, weights_for("quality", group), group)


def financial_health_score(
    metrics: dict[str, Optional[float]], sector: Optional[str]
) -> Optional[float]:
    """Financial Health/100: liquidity, leverage, solvency.

    Industrial/REIT weights: current_ratio 25, quick_ratio 15,
    interest_coverage 20, net_debt_ebitda 25, altman_z 15.
    Financials: current_ratio 40, quick_ratio 30, altman_z 30
    (net-debt / interest coverage are not meaningful for banks/insurers).
    """
    group = sector_group(sector)
    return _weighted(metrics, weights_for("health", group), group)


def valuation_score(
    metrics: dict[str, Optional[float]], sector: Optional[str]
) -> Optional[float]:
    """Valuation/100: cheapness relative to sector bands.

    Higher = cheaper. Industrial weights: pe 25, pb 20, ev_ebitda 25,
    ev_sales 15, fcf_yield 15. Financials: pe 35, pb 45, dividend_yield 20
    (EV multiples not meaningful for banks; P/B is the primary bank multiple).
    """
    group = sector_group(sector)
    return _weighted(metrics, weights_for("valuation", group), group)
