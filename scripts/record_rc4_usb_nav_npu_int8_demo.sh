#!/usr/bin/env bash
set -euo pipefail
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Record RC4 USB navigation NPU INT8 demo for 30 seconds."
  echo "Usage: bash scripts/record_rc4_usb_nav_npu_int8_demo.sh"
  exit 0
fi
cd /home/su/桌面/visionguard
.venv/bin/python scripts/visionguard_final_console_rc4_usb_nav.py \
  --seconds 30 \
  --display-scale 0.65 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device NPU \
  --auto-device \
  --class-profile riding \
  --ui-mode demo \
  --prefer-int8 \
  --usb-imu-enable \
  --usb-imu-port auto \
  --usb-imu-protocol auto \
  --gps-enable \
  --gps-port auto \
  --gps-protocol auto \
  --voice-probe \
  --record \
  --record-path data/demo_recordings/visionguard_rc4_usb_nav_npu_int8_demo.mp4 \
  --save-screenshot \
  --screenshot-path data/demo_recordings/visionguard_rc4_usb_nav_npu_int8_demo.jpg
