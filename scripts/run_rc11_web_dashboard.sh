#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
mkdir -p logs/rc11 reports/rc11
.venv/bin/python scripts/visionguard_rc11_web_dashboard.py --host "${RC11_HOST:-0.0.0.0}" --port "${RC11_PORT:-8015}" --mode "${RC11_MODE:-demo}" "$@"
