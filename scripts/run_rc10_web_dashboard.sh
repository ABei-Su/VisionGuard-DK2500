#!/usr/bin/env bash
set -u
cd /home/su/桌面/visionguard || exit 1

.venv/bin/python scripts/visionguard_rc10_web_dashboard.py \
  --host 0.0.0.0 \
  --port 8008 \
  --mode live \
  --enable-cameras \
  --enable-lidar \
  --enable-h30-ui \
  --enable-g60-ui \
  --yolo-mode real \
  --yolo-device AUTO \
  --prefer-int8

