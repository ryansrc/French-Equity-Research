/**
 * FER frontend types mirroring the backend API contracts (Pydantic schemas in backend/app/schemas.py).
 * All financial values are Optional: missing data arrives as null, never 0.
 */

export type Security = {
  id: string;
  symbol: string;
  isin: string | null;
  currency: string;
  market: string | null;
  listing_date: string | null;
  company_id: string;
};

export type Company = {
  id: string;
  siren: string | null;
  name: string;
  legal_name: string | null;
  market: string;
  sector: string | null;
  industry: string | null;
  isin: string | null;
  lei: string | null;
  naf_code: string | null;
  address: string | null;
  website: string | null;
  ipo_date: string | null;
  is_delisted: boolean;
  delisted_date: string | null;
  securities: Security[];
  periods: unknown[];
  data_completeness: number | null;
};

export type FinancialPeriod = {
  id: string;
  period_type: string;
  period_start: string | null;
  period_end: string | null;
  fiscal_year: number | null;
  is_consolidated: boolean;
  currency: string;
  period_label: string | null;
};

export type FinancialFact = {
  id: string;
  concept: string;
  value: number | null;
  unit: string | null;
  currency: string;
  context: string | null;
  fiscal_year: number | null;
  period_type: string | null;
  collected_at: string;
};

export type Financials = {
  company_id: string;
  periods: FinancialPeriod[];
  facts: FinancialFact[];
};

export type ComputedMetric = {
  metric_name: string;
  value: number | null;
  unit: string | null;
  fiscal_year: number | null;
  formula: string | null;
};

export type Metrics = {
  company_id: string;
  metrics: ComputedMetric[];
};

export type Document = {
  id: string;
  source: string;
  document_type: string;
  title: string;
  published_at: string | null;
  collected_at: string;
  sha256: string;
  file_format: string;
};

export type ScreenerFilters = {
  market?: string | null;
  sector?: string | null;
  min_quality_score?: number | null;
  min_roic?: number | null;
  min_fcf_yield?: number | null;
  max_pe?: number | null;
  max_ev_ebitda?: number | null;
  page?: number;
  page_size?: number;
  sort_by?: string | null;
  sort_order?: 'asc' | 'desc';
};

export type ScreenerRow = {
  id: string;
  name: string;
  symbol: string | null;
  market: string | null;
  sector: string | null;
  quality_score: number | null;
  roic: number | null;
  fcf_yield: number | null;
  pe: number | null;
  ev_ebitda: number | null;
  data_completeness: number | null;
};

export type ScreenerResponse = {
  items: ScreenerRow[];
  total: number;
};

export type DCFHypotheses = {
  revenue_start: number | null;
  growth_rate: number | null;
  operating_margin: number | null;
  tax_rate: number | null;
  capex: number | null;
  working_capital_change: number | null;
  wacc: number | null;
  terminal_growth: number | null;
  net_debt: number | null;
  shares_outstanding: number | null;
  current_price: number | null;
};

export type DCFScenario = {
  name: string;
  enterprise_value: number | null;
  equity_value: number | null;
  value_per_share: number | null;
  margin_of_safety: number | null;
};

export type Valuation = {
  company_id: string;
  hypotheses: DCFHypotheses;
  scenarios: DCFScenario[];
};

export type Watchlist = {
  id: string;
  name: string;
};

export type WatchlistCompany = {
  id: string;
  name: string;
  market: string | null;
  sector: string | null;
  isin: string | null;
};

export type MarketOverview = {
  companies_count: number;
  by_market: Record<string, number>;
  by_sector: Record<string, number>;
  latest_publications: unknown[];
};

export type IngestionRun = {
  source: string;
  status: string;
  last_run_at: string | null;
  records_processed: number;
  error_message: string | null;
};
