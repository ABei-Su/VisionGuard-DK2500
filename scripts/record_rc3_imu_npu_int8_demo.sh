#!/usr/bin/env bash
set -euo pipefail
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Record RC3 IMU + NPU INT8 demo for 30 seconds."
  echo "Usage: bash scripts/record_rc3_imu_npu_int8_demo.sh"
  exit 0
fi
cd /home/su/桌面/visionguard
.venv/bin/python scripts/visionguard_final_console_rc3_imu.py \
  --seconds 30 \
  --display-scale 0.65 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device NPU \
  --auto-device \
  --class-profile riding \
  --ui-mode demo \
  --prefer-int8 \
  --imu-enable \
  --imu-port auto \
  --voice-probe \
  --record \
  --record-path data/demo_recordings/visionguard_rc3_imu_npu_int8_demo.mp4 \
  --save-screenshot \
  --screenshot-path data/demo_recordings/visionguard_rc3_imu_npu_int8_demo.jpg
