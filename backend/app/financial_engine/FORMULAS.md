# FER Financial Engine — formula reference

`backend/app/financial_engine/` implements every documented formula. Golden
rule: **missing data = NULL, never 0**. Division by zero, undefined CAGR
bases, non-positive denominators where documented, and sector-excluded
metrics all produce NULL rows in `computed_metrics`. Each row stores
`formula` (human readable) and `inputs` (the facts actually used) for
traceability.

## Fiscal-year alignment

Series (CAGR, Piotroski deltas) are matched on `FinancialPeriod.fiscal_year`,
not on calendar dates, so staggered fiscal calendars line up by year. A
3-year CAGR ending at fiscal year `t` requires facts at `t` and `t-3`
exactly; otherwise it is NULL.

## Concept aliases

Each metric reads the first non-null fact among its concept alias list
(`backend/app/financial_engine/config.py`), e.g. revenue tries
`RevenueFromContractsWithCustomer`, `Revenues`, `Revenue`, `SalesRevenueNet`.
Balance-sheet facts are instant facts; income/cash-flow facts are duration
facts. The engine reads whatever is linked to the period — it never
re-classifies.

## Growth

| Metric | Formula | Unit | NULL conditions |
|---|---|---|---|
| revenue_cagr_3y/5y/10y | (rev_t / rev_t-n)^(1/n) - 1 | percent | missing years, n <= 0, rev_t-n <= 0, rev_t < 0 |
| ebit_cagr_3y | (EBIT_t / EBIT_t-3)^(1/3) - 1 | percent | same rules on EBIT |
| eps_cagr_3y | (EPS_t / EPS_t-3)^(1/3) - 1 | percent | net income used as EPS proxy when per-share facts absent |

## Profitability

| Metric | Formula | Unit | NULL conditions |
|---|---|---|---|
| gross_margin | (revenue - COGS) / revenue | percent | revenue missing/0, COGS missing |
| ebitda_margin | EBITDA / revenue | percent | revenue missing/0; EBITDA = direct fact or EBIT + D&A |
| ebit_margin | EBIT / revenue | percent | revenue missing/0 |
| net_margin | net income / revenue | percent | revenue missing/0 |
| roe | net income / total equity | percent | equity missing or 0 (negative equity allowed → negative ROE) |
| roa | net income / total assets | percent | assets missing or 0 |
| roic | NOPAT / (equity + net debt) | percent | banks/insurers: NULL (sector rule); NOPAT = EBIT when no tax fact; invested capital <= 0 → NULL |

## Cash flow

| Metric | Formula | Unit | NULL conditions |
|---|---|---|---|
| ocf | net cash from operating activities | eur | missing |
| capex- | \|payments to acquire PP&E\| (outflow stored negative → positive) | eur | missing |
| fcf | ocf - capex | eur | either component missing |
| fcf_margin | fcf / revenue | percent | fcf or revenue missing, revenue 0 |
| fcf_conversion | fcf / net income | ratio | net income missing or 0 |
| fcf_cagr_3y | (FCF_t / FCF_t-3)^(1/3) - 1 | percent | same CAGR rules on FCF series |

## Debt / financial health

| Metric | Formula | Unit | NULL conditions |
|---|---|---|---|
| net_debt | total debt - cash (LT debt + ST debt; missing component = 0 if the other is present) | eur | banks/insurers: NULL; both debt and cash missing |
| net_debt_ebitda | net_debt / EBITDA | ratio | banks/insurers: NULL; EBITDA missing or 0 |
| interest_coverage | EBIT / interest expense | ratio | interest expense missing or 0 |
| current_ratio | current assets / current liabilities | ratio | either missing, liabilities 0 |
| quick_ratio | (current assets - inventory) / current liabilities | ratio | CA or CL missing; inventory missing treated as 0 |
| altman_z | 1.2·WC/TA + 1.4·RE/TA + 3.3·EBIT/TA + 0.6·MVE/TL + 1.0·Sales/TA | ratio | any component missing incl. market cap (price × shares) |
| piotroski_f | sum of 9 binary criteria (roa>0, cfo>0, Δroa>0, cfo/TA > roa, Δleverage<=0, Δliquidity>0, Δshares<=0, Δmargin>0, Δturnover>0) | score 0-9 | missing input => criterion fails (conservative); needs prior fiscal year |

## Valuation (market-data driven)

| Metric | Formula | Unit | NULL conditions |
|---|---|---|---|
| pe | price / diluted EPS (basic fallback) | ratio | no price, EPS missing or <= 0 |
| pb | price / (equity / shares) | ratio | no price, book value missing or <= 0 |
| ev_ebitda | (market cap + net debt) / EBITDA | ratio | banks/insurers: NULL; EBITDA <= 0 or missing; no market data |
| ev_ebit | EV / EBIT | ratio | same, EBIT <= 0 |
| ev_sales | EV / revenue | ratio | same, revenue <= 0 |
| fcf_yield | fcf / market cap | percent | no market cap or fcf missing |
| dividend_yield | DPS / price (total dividends / shares fallback) | percent | no price |

Market cap = latest close (adjusted close preferred) × latest
shares-outstanding fact. EV = market cap + net debt.

## Dividends / dilution

| Metric | Formula | Unit | NULL conditions |
|---|---|---|---|
| dividend_payout | dividends / net income × 100 (DPS/EPS equivalent when per-share facts exist) | percent | net income missing or <= 0 |
| dilution_1y | (shares_t / shares_t-1 - 1) × 100 | percent | share counts missing or start <= 0 |
| dilution_3y | (shares_t / shares_t-3 - 1) × 100 | percent | same, 3-year spacing |

## Market statistics

| Metric | Formula | Unit | NULL conditions |
|---|---|---|---|
| volatility | sample stdev of daily returns × sqrt(252) × 100 | percent | fewer than 30 returns |
| max_drawdown | min over time of (price - running peak) / running peak × 100 | percent | no valid prices |

## Composite scores (each 0..100)

Each component is mapped to a 0..100 sub-score via a linear band (config.py
`Band`, e.g. roe: 0% → 0, 15% → 100, clamped). The score is the
weight-weighted average of available components; weights of missing metrics
are prorated over the rest. No components available → NULL.

Quality /100 — industrial: roic 30, roe 20, net_margin 15, ebitda_margin 15,
fcf_conversion 20. Financial: roe 40, roa 30, net_margin 30. REIT: as
industrial.

Financial Health /100 — industrial/REIT: current_ratio 25, quick_ratio 15,
interest_coverage 20, net_debt_ebitda 25, altman_z 15. Financial:
current_ratio 40, quick_ratio 30, altman_z 30.

Valuation /100 (higher = cheaper) — industrial: pe 25, pb 20, ev_ebitda 25,
ev_sales 15, fcf_yield 15. Financial: pe 35, pb 45, dividend_yield 20. REIT:
as industrial.

Sector normalization: bands/weights are selected per sector group
(industrial / financial / reit) via `sector_group(company.sector)`;
banks/insurers map to `financial`, REITs to `reit`, everything else
`industrial`.

## DCF

`dcf_valuation(hypotheses)` returns bear / base / bull scenarios with
enterprise value, equity value, value per share and margin of safety vs
current price. Five-year FCF projection (revenue × margin × (1-tax) − capex
− ΔWC) plus Gordon terminal value (`wacc > terminal_growth` required).
Bear = base growth/margin − 5pp; bull = +5pp; margins clamped at 0, growth
at -90%. Any missing required input → scenario NULL.

## Writing results

`compute_period(session, company, period)` upserts all metric rows plus
market stats; `compute_company` adds the three composite scores on the
latest period. Upsert key: `(company_id, period_id, metric_name)`.
