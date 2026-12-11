"""Pydantic v2 schemas for the FER API.

All financial values are Optional: missing data is null, never 0.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Base config
# ---------------------------------------------------------------------------
class BaseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Companies / referential
# ---------------------------------------------------------------------------
class CompanyBase(BaseSchema):
    siren: Optional[str] = None
    name: str
    legal_name: Optional[str] = None
    market: str
    sector: Optional[str] = None
    industry: Optional[str] = None
    isin: Optional[str] = None
    lei: Optional[str] = None
    naf_code: Optional[str] = None
    address: Optional[str] = None
    website: Optional[str] = None
    ipo_date: Optional[date] = None
    is_delisted: bool = False
    delisted_date: Optional[date] = None


class CompanyCreate(CompanyBase):
    pass


class CompanyOut(CompanyBase):
    id: UUID


class SecurityBase(BaseSchema):
    symbol: str
    isin: Optional[str] = None
    currency: str = "EUR"
    market: Optional[str] = None
    listing_date: Optional[date] = None


class SecurityOut(SecurityBase):
    id: UUID
    company_id: UUID


class CompanyDetail(CompanyOut):
    securities: list[SecurityOut] = []
    periods: list[Any] = []
    data_completeness: Optional[float] = None  # 0..100


class PaginatedCompanies(BaseSchema):
    items: list[CompanyOut]
    total: int
    page: int
    page_size: int


# ---------------------------------------------------------------------------
# Financial facts / periods
# ---------------------------------------------------------------------------
class FinancialFactOut(BaseSchema):
    id: UUID
    concept: str
    value: Optional[Decimal] = None
    unit: Optional[str] = None
    currency: str = "EUR"
    context: Optional[str] = None
    fiscal_year: Optional[int] = None
    period_type: Optional[str] = None
    collected_at: str


class FinancialPeriodOut(BaseSchema):
    id: UUID
    period_type: str
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    fiscal_year: Optional[int] = None
    is_consolidated: bool
    currency: str = "EUR"
    period_label: Optional[str] = None


class FinancialsOut(BaseSchema):
    company_id: UUID
    periods: list[FinancialPeriodOut]
    facts: list[FinancialFactOut]


# ---------------------------------------------------------------------------
# Computed metrics / scores
# ---------------------------------------------------------------------------
class ComputedMetricOut(BaseSchema):
    metric_name: str
    value: Optional[float] = None
    unit: Optional[str] = None
    fiscal_year: Optional[int] = None
    formula: Optional[str] = None


class MetricsOut(BaseSchema):
    company_id: UUID
    metrics: list[ComputedMetricOut]


class CompanyScores(BaseSchema):
    company_id: UUID
    quality_score: Optional[float] = None
    financial_health_score: Optional[float] = None
    valuation_score: Optional[float] = None
    coverage: Optional[dict] = None  # which inputs were present


# ---------------------------------------------------------------------------
# Screener
# ---------------------------------------------------------------------------
class ScreenerRequest(BaseSchema):
    market: Optional[str] = None
    sector: Optional[str] = None
    min_market_cap: Optional[float] = None
    max_market_cap: Optional[float] = None
    min_roic: Optional[float] = None
    min_quality_score: Optional[float] = None
    min_fcf_yield: Optional[float] = None
    max_pe: Optional[float] = None
    max_ev_ebitda: Optional[float] = None
    page: int = Field(1, ge=1)
    page_size: int = Field(50, ge=1, le=200)
    sort_by: Optional[str] = None
    sort_order: str = Field("asc", pattern="^(asc|desc)$")


class ScreenerRow(BaseSchema):
    id: UUID
    name: str
    symbol: Optional[str] = None
    market: Optional[str] = None
    sector: Optional[str] = None
    quality_score: Optional[float] = None
    roic: Optional[float] = None
    fcf_yield: Optional[float] = None
    pe: Optional[float] = None
    ev_ebitda: Optional[float] = None
    data_completeness: Optional[float] = None


class ScreenerOut(BaseSchema):
    items: list[ScreenerRow]
    total: int


# ---------------------------------------------------------------------------
# Valuation / DCF
# ---------------------------------------------------------------------------
class DCFHypotheses(BaseSchema):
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


class DCFScenario(BaseSchema):
    name: str  # bear | base | bull
    enterprise_value: Optional[float] = None
    equity_value: Optional[float] = None
    value_per_share: Optional[float] = None
    margin_of_safety: Optional[float] = None


class ValuationOut(BaseSchema):
    company_id: UUID
    hypotheses: DCFHypotheses
    scenarios: list[DCFScenario]


# ---------------------------------------------------------------------------
# Watchlists
# ---------------------------------------------------------------------------
class WatchlistBase(BaseSchema):
    name: str


class WatchlistCreate(WatchlistBase):
    pass


class WatchlistOut(WatchlistBase):
    id: UUID


class WatchlistItemAdd(BaseSchema):
    company_id: UUID


# ---------------------------------------------------------------------------
# Market overview / ingestion
# ---------------------------------------------------------------------------
class MarketOverview(BaseSchema):
    companies_count: int
    by_market: dict[str, int]
    by_sector: dict[str, int]
    latest_publications: list[dict] = []


class IngestionStatus(BaseSchema):
    source: str
    status: str
    last_run_at: Optional[str] = None
    records_processed: int = 0
