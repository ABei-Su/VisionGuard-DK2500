#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

.venv/bin/python scripts/visionguard_final_console_v3.py \
  --display-scale 0.65 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --class-profile riding \
  --front-yolo-every-n 3 \
  --rear-yolo-every-n 8

