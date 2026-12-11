# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Individual investor managing personal capital. Uses FER for personal fundamental analysis of French listed companies — no professional or institutional audience confirmed.

## Product Purpose

Personal, self-hosted fundamental analysis application covering all French listed companies (Euronext Paris, Euronext Growth, Euronext Access). Allows researching, filtering, analyzing, and comparing French listed companies from historical financial data and regulatory publications. No trading or order execution.

## Positioning

No commercial API, no AI/LLM, no trading, no paid subscription. All data traced back to its original source; missing data is never treated as zero. Entirely self-hosted via Docker Compose, free to operate, open-source dependencies only.

## Operating Context

Single-user localhost only. Daily active use. Data collection scheduled via fer-scheduler (AMF / Info-Financière publications, ESEF/XBRL via Arelle, INSEE/SIRENE enrichment, Stooq/Yahoo prices). Runs as 5 Docker Compose services (fer-frontend, fer-api, fer-worker, fer-scheduler, fer-db) on an internal network; PostgreSQL never exposed publicly. Frontend served on http://127.0.0.1:8080 via Nginx proxying /api to fer-api:8000 (bound to loopback only).

## Capabilities and Constraints

Capabilities:
- Screener with combined filters, sorting, pagination, CSV export, watchlist add
- Company detail pages (9 tabs: Overview, Financials, Valuation/DCF, Growth, Profitability, Balance Sheet, Cash Flow, Stock Performance, Documents)
- Comparator (up to 5 companies)
- Watchlists (create, view members, add company)
- Quality / Financial Health / Valuation scores (0–100 each, prorated over available data)
- Bear/base/bull DCF valuation module
- 14-table relational model (long fact model, one row per fact, never one column per year)

Constraints:
- Missing data is null, never 0 (enforced in engine, API, and frontend rendering as "—")
- No commercial or paid APIs; no AI/LLM; no trading or order execution
- All figures traceable to source documents (documents.sha256, archived raw documents)
- Collection re-runs are idempotent (no duplicates)
- Ratios only compared across compatible period/currency/perimeter
- ≥3 historical fiscal years where source documents allow
- All 13 acceptance criteria from README.md must hold

## Brand Commitments

Name: FER (French Equity Research). No other brand constraints confirmed.

## Evidence on Hand

README.md at project root (full acceptance criteria, architecture, data model, security notes). 40 backend tests passing (36 unit + 4 integration). Frontend `tsc`, `eslint`, and `npm run build` all clean. `docker compose config` valid; stack running locally. No testimonials, customers, benchmarks, pricing, or licensing claims exist — none fabricated.

## Product Principles

1. No commercial API, no AI/LLM, no trading, no paid subscription.
2. All data traceable to its original source; missing data never zeroed.
3. Self-hosted via Docker Compose; PostgreSQL never exposed publicly.
4. Idempotent collection — re-runs never create duplicates.
5. Ratios only compared across compatible period, currency, and perimeter.
6. Missing data explicitly signaled as null ("—"), never inferred.

## Accessibility & Inclusion

No product-specific accessibility requirement established. Omit when no product-specific requirement was established.
