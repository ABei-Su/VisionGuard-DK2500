#!/usr/bin/env bash
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
mkdir -p logs/rc10_3 reports/rc10_3
exec .venv/bin/python scripts/visionguard_rc10_3_web_dashboard.py \
  --host 0.0.0.0 \
  --port "${RC10_3_PORT:-8013}" \
  --mode live \
  --enable-cameras \
  --enable-lidar \
  --enable-h30-ui \
  --enable-g60-ui \
  --yolo-mode real \
  --yolo-device AUTO \
  --prefer-int8
