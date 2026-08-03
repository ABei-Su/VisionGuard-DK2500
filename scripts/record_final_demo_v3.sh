#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

.venv/bin/python scripts/visionguard_final_console_v3.py \
  --seconds 30 \
  --display-scale 0.65 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --class-profile riding \
  --record \
  --record-path data/demo_recordings/visionguard_final_v3_real.mp4 \
  --save-screenshot \
  --screenshot-path data/demo_recordings/visionguard_final_v3_real.jpg

