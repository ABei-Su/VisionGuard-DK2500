#!/usr/bin/env bash
set -euo pipefail
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Record a 30-second VisionGuard RC2 INT8 NPU demo."
  echo "Usage: bash scripts/record_rc2_int8_npu_demo.sh"
  exit 0
fi
cd /home/su/桌面/visionguard
.venv/bin/python scripts/visionguard_final_console_rc2_int8.py \
  --seconds 30 \
  --display-scale 0.65 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device NPU \
  --auto-device \
  --class-profile riding \
  --ui-mode demo \
  --prefer-int8 \
  --record \
  --record-path data/demo_recordings/visionguard_rc2_int8_npu_demo.mp4 \
  --save-screenshot \
  --screenshot-path data/demo_recordings/visionguard_rc2_int8_npu_demo.jpg

