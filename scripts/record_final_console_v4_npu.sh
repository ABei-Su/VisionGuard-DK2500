#!/usr/bin/env bash
set -euo pipefail

cd /home/su/桌面/visionguard

.venv/bin/python scripts/visionguard_final_console_v4.py \
  --seconds 30 \
  --display-scale 0.65 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device NPU \
  --class-profile riding \
  --ui-mode demo \
  --auto-device \
  --record \
  --record-path data/demo_recordings/visionguard_final_v4_npu_real.mp4 \
  --save-screenshot \
  --screenshot-path data/demo_recordings/visionguard_final_v4_npu_real.jpg

