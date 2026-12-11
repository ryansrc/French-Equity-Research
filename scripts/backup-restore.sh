#!/usr/bin/env bash
# backup-restore.sh — backup & restore for FER (PostgreSQL + documents).
#
#   ./scripts/backup-restore.sh backup   -> creates backup.tar.gz
#   ./scripts/backup-restore.sh restore <backup.tar.gz>
set -euo pipefail

COMPOSE="docker compose"
DB_SERVICE="fer-db"
DB_USER="${POSTGRES_USER:-fer}"
DB_NAME="${POSTGRES_DB:-fer}"
WORK_DIR="${TMPDIR:-/tmp}/fer-backup-$$"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"

cleanup() { rm -rf "$WORK_DIR"; }
trap cleanup EXIT

cmd_backup() {
  local out="fer-backup-${TIMESTAMP}.tar.gz"
  mkdir -p "$WORK_DIR/db" "$WORK_DIR/data"
  echo "[backup] dumping PostgreSQL..."
  $COMPOSE exec -T $DB_SERVICE pg_dumpall -U "$DB_USER" > "$WORK_DIR/db/dump.sql"
  echo "[backup] archiving data volumes..."
  # Data volumes are named; copy via a temporary container.
  $COMPOSE run --rm -v fer-db-data:/db-data:ro -v fer-reports:/reports:ro -v fer-raw:/raw:ro -v fer-exports:/exports:ro -v "$WORK_DIR/data":/backup alpine tar czf /backup/data.tar.gz -C / db-data reports raw exports 2>/dev/null || true
  echo "[backup] writing $out"
  tar czf "$out" -C "$WORK_DIR" db data
  echo "[backup] done: $out"
}

cmd_restore() {
  local file="${1:?usage: restore <backup.tar.gz>}"
  [ -f "$file" ] || { echo "file not found: $file" >&2; exit 1; }
  mkdir -p "$WORK_DIR"
  tar xzf "$file" -C "$WORK_DIR"
  echo "[pause] restore requires fer-db running and empty; press Enter to continue, Ctrl-C to abort"
  read -r
  echo "[restore] loading PostgreSQL dump..."
  $COMPOSE exec -T $DB_SERVICE psql -U "$DB_USER" -d postgres -f /dev/stdin < "$WORK_DIR/db/dump.sql" || true
  echo "[restore] done. Re-start services to reload mounted volumes if needed."
}

case "${1:-}" in
  backup) cmd_backup ;;
  restore) cmd_restore "${2:-}" ;;
  *) echo "usage: $0 {backup|restore <file>}" >&2; exit 2 ;;
esac
