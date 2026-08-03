#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
mkdir -p logs/rc10_4 reports/rc10_4
.venv/bin/python scripts/visionguard_rc10_4_web_dashboard.py \
  --host "${RC10_4_HOST:-0.0.0.0}" \
  --port "${RC10_4_PORT:-8014}" \
  --mode "${RC10_4_MODE:-demo}" \
  "$@"
