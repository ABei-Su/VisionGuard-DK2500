#!/usr/bin/env bash
set -euo pipefail
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Record RC4.5 polished mock demo inside data/demo_recordings."
  echo "Usage: bash scripts/record_rc45_polished_mock_demo.sh"
  exit 0
fi
cd /home/su/桌面/visionguard
.venv/bin/python scripts/visionguard_final_console_rc45_polished.py \
  --seconds 20 \
  --display-scale 0.65 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device NPU \
  --auto-device \
  --class-profile riding \
  --ui-mode demo \
  --prefer-int8 \
  --usb-imu-enable \
  --usb-imu-mock \
  --gps-enable \
  --gps-mock \
  --voice-probe \
  --record \
  --record-path data/demo_recordings/visionguard_rc45_polished_mock.mp4 \
  --save-screenshot \
  --screenshot-path data/demo_recordings/visionguard_rc45_polished_mock.jpg
