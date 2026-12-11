"""FER financial engine — computed ratios, scores and DCF.

Public API:
    compute_period(session, company, period)  -> list[ComputedMetric]
    compute_company(session, company)         -> list[ComputedMetric]  (all periods)
    compute_all(session)                      -> dict[company_id, list[ComputedMetric]]
    dcf_valuation(hypotheses)                 -> dict  (bear / base / bull)

Conventions (enforced everywhere, tested):
* Missing data yields NULL, never 0.
* Division by zero, negative denominators where documented, and missing
  inputs all yield NULL.
* Fiscal years are aligned by FinancialPeriod.fiscal_year (staggered fiscal
  calendars are matched by year, not by calendar date).
* Sector-specific rules apply to banks/insurers (financial) and REITs.
* Every computed row is written to computed_metrics with formula and inputs
  recorded for traceability.
"""

from app.financial_engine.compute import (
    compute_all,
    compute_company,
    compute_period,
)
from app.financial_engine.dcf import dcf_valuation
from app.financial_engine.config import EngineConfig

__all__ = [
    "compute_all",
    "compute_company",
    "compute_period",
    "dcf_valuation",
    "EngineConfig",
]
