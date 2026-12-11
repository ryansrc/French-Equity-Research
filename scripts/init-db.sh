#!/usr/bin/env bash
# init-db.sh — runs once when fer-db first initializes.
# Enables pgcrypto (uuid generation) and creates extensions used by FER.
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
  CREATE EXTENSION IF NOT EXISTS pgcrypto;
  CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
EOSQL
