#!/usr/bin/env bash
# scheduler-entrypoint.sh — fer-scheduler: run the scheduled collection loop.
set -euo pipefail

echo "[fer-scheduler] starting scheduler..."
exec python -m app.scheduler
