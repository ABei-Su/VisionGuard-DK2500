#!/usr/bin/env bash
set -euo pipefail
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Run RC3 IMU + NPU INT8 demo window mode."
  echo "Usage: bash scripts/run_rc3_imu_npu_int8_demo.sh"
  exit 0
fi
cd /home/su/桌面/visionguard
.venv/bin/python scripts/visionguard_final_console_rc3_imu.py \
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
  --voice-probe
