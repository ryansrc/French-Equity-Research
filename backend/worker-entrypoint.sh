#!/usr/bin/env bash
# worker-entrypoint.sh — fer-worker: run the collection worker.
set -euo pipefail

echo "[fer-worker] starting collection worker..."
exec python -m app.worker
