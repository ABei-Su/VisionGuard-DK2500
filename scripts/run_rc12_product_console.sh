#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
PY="${PY:-.venv/bin/python}"
"$PY" scripts/visionguard_rc12_product_console.py \
  --mode live \
  --window-width 1920 \
  --window-height 1080 \
  --enable-cameras \
  --enable-lidar \
  --enable-h30-ui \
  --enable-g60-ui \
  --yolo-mode real \
  --yolo-device AUTO \
  --prefer-int8 \
  --det-thres 0.20 \
  --yolo-target-fps 5 \
  --yolo-every-n 1 \
  "$@"

