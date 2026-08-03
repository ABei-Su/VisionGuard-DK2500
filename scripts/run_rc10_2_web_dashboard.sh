#!/usr/bin/env bash
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
mkdir -p logs/rc10_2 reports/rc10_2
exec .venv/bin/python scripts/visionguard_rc10_2_web_dashboard.py \
  --host 0.0.0.0 \
  --port "${RC10_2_PORT:-8012}" \
  --mode live \
  --enable-cameras \
  --enable-lidar \
  --enable-h30-ui \
  --enable-g60-ui \
  --yolo-mode real \
  --yolo-device AUTO \
  --prefer-int8
