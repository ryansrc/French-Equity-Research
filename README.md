# French Equity Research (FER)

Personal, self-hosted fundamental analysis application covering all French listed
companies (Euronext Paris, Euronext Growth, Euronext Access).

**No commercial API. No AI/LLM. No trading. No paid subscription.** All data is
traced back to its original source; missing data is never treated as zero.

## Architecture

| Service | Role |
|---|---|
| fer-frontend | React (Vite + Tailwind + Recharts) served by Nginx |
| fer-api | FastAPI + SQLAlchemy 2 (async) + Pydantic |
| fer-worker | Collection & processing (AMF, ESEF/XBRL via Arelle, prices) |
| fer-scheduler | Scheduled collection loop |
| fer-db | PostgreSQL 16 (internal network, not exposed publicly) |

Only `fer-frontend` (port 80) is exposed to the host. `fer-api` is bound to
`127.0.0.1:8000` for local debugging. PostgreSQL is never exposed publicly.

## Requirements

- Docker + Docker Compose
- (optional, local dev) Python 3.13, Node 20+

## Quick start

```bash
cp .env.example .env
# adapt passwords in .env, then:
docker compose up -d --build
```

- App: http://localhost (Nginx)
- API docs: http://localhost:8000/api/docs (bound to 127.0.0.1:8000)
- API health: http://localhost:8000/healthz

Migrations run automatically on API startup (`alembic upgrade head`) via
`entrypoint.sh`. `scripts/init-db.sh` enables `pgcrypto`/`uuid-ossp` on first
DB initialization.

## Repository layout

```
backend/          FastAPI app, models, API, collectors, worker, scheduler
backend/migrations/   Alembic migrations
frontend/         React + Vite + TypeScript + Tailwind + Recharts
data/             raw / processed / reports / exports (volumes)
scripts/          init-db.sh, backup-restore.sh
docker-compose.yml
.env.example
```

## Data model (long, traceable)

- `companies`, `securities` (one company → many instruments)
- `financial_periods` (duration/instant, consolidated/individual)
- `documents` (archived raw report + SHA256 + source URL)
- `financial_facts` (one row per fact, never one column per year)
- `daily_prices`, `company_events`
- `computed_metrics` (ratios, scores — NULL when inputs missing)
- `data_sources`, `ingestion_runs` (provenance & replay)
- `watchlists`, `watchlist_items`, `portfolios`, `portfolio_positions`

Every fact stores: source, collection date, publication date, document,
company, period, concept (XBRL), value, unit, currency, context, dimensions.

## Development

Backend tests:
```bash
cd backend
pip install -r requirements.txt
pytest
```

Frontend:
```bash
cd frontend
npm ci
npm run build
```

## Acceptance criteria

1. Referential covers all listed companies in the source, incl. delistings &
   market changes (`is_delisted`, `company_events`).
2. Financials collected from verifiable sources (data.gouv.fr, AMF, ESEF/XBRL,
   INSEE, Stooq) — never fabricated.
3. ≥3 historical fiscal years where source documents allow.
4. Ratios only compared across compatible period/currency/perimeter.
5. All ratios computed & unit-tested (`backend/tests`).
6. Missing data explicitly null, never 0.
7. Figures traceable to source documents (`documents.sha256`).
8. Screener with combined filters works.
9. Company pages show historical data.
10. Comparison of up to 5 companies works.
11. Collection re-runs are idempotent (no duplicates).
12. Backups restorable (`scripts/backup-restore.sh`).
13. Entire stack runs with `docker compose`.

## Backup / restore

```bash
./scripts/backup-restore.sh backup
# -> fer-backup-YYYYMMDD-HHMMSS.tar.gz
./scripts/backup-restore.sh restore fer-backup-....tar.gz
```

## Security notes

- Secrets only in `.env` (gitignored); see `.env.example`.
- PostgreSQL not exposed publicly.
- Add authentication if exposing beyond LAN; rate-limit sensitive endpoints.
