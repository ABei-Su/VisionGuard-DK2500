#!/usr/bin/env bash
set -euo pipefail

cd /home/su/桌面/visionguard

.venv/bin/python scripts/visionguard_final_console_v4.py \
  --display-scale 0.65 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device NPU \
  --class-profile riding \
  --ui-mode demo \
  --auto-device

