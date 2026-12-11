#!/usr/bin/env bash
# entrypoint.sh — fer-api: run migrations, then start uvicorn.
set -euo pipefail

echo "[fer-api] waiting for PostgreSQL..."
for i in $(seq 1 60); do
  if pg_isready -h "${POSTGRES_SERVER}" -p "${POSTGRES_PORT}" -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" >/dev/null 2>&1; then
    echo "[fer-api] PostgreSQL is ready."
    break
  fi
  if [ "$i" -eq 60 ]; then
    echo "[fer-api] PostgreSQL not reachable, exiting." >&2
    exit 1
  fi
  sleep 2
done

echo "[fer-api] running Alembic migrations..."
python -m alembic upgrade head

echo "[fer-api] starting uvicorn..."
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${API_PORT:-8000}"
