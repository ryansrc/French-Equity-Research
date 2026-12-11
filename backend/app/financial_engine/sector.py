"""Sector-specific rules.

Banks, insurers and REITs do not map cleanly onto the industrial formula set:
interest-bearing debt is operational for financials, EV multiples are not
meaningful for banks, and FCF is not the right cash measure for REITs.
This module centralises those decisions so formula code stays generic.
"""

from __future__ import annotations

from typing import Optional

from app.financial_engine.config import FINANCIAL, INDUSTRIAL, REIT, sector_group


# Metrics that are not applicable (must be NULL) for a sector group.
NOT_APPLICABLE: dict[str, set[str]] = {
    FINANCIAL: {
        "net_debt",
        "net_debt_ebitda",
        "interest_coverage",
        "roic",
        "ev_ebitda",
        "ev_ebit",
        "ev_sales",
        # Leverage-based metrics are not meaningful for banks/insurers.
    },
    REIT: set(),
    INDUSTRIAL: set(),
}


def is_applicable(metric_name: str, sector: Optional[str]) -> bool:
    group = sector_group(sector)
    return metric_name not in NOT_APPLICABLE.get(group, set())
