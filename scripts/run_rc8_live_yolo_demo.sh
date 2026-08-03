#!/usr/bin/env bash
set -u
cd /home/su/桌面/visionguard
mkdir -p logs/rc8 reports/rc8 recordings/rc8
.venv/bin/python scripts/visionguard_rc8_live_console.py \
  --mode live \
  --page cameras \
  --ui-mode presentation \
  --window-width 1600 \
  --window-height 900 \
  --display-scale 1.0 \
  --seconds 120 \
  --enable-cameras \
  --enable-lidar \
  --enable-h30-ui \
  --enable-h30-record \
  --enable-h30-shadow-risk \
  --enable-h30-fusion \
  --enable-g60-ui \
  --enable-g60-record \
  --enable-g60-shadow-context \
  --enable-g60-fusion \
  --yolo-mode real \
  --yolo-device AUTO \
  --prefer-int8 \
  --yolo-cameras front \
  --yolo-target-fps 5 \
  --yolo-every-n 3 \
  --profile-latency \
  --record-dir recordings/rc8
