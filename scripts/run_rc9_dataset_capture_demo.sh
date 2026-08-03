#!/usr/bin/env bash
set -u
cd /home/su/桌面/visionguard
mkdir -p logs/rc9 datasets/visionguard
.venv/bin/python scripts/visionguard_rc9_dataset_capture.py \
  --headless \
  --seconds 10 \
  --fps 5 \
  --save-every-n 2 \
  --enable-cameras \
  --enable-lidar \
  --enable-h30-ui \
  --enable-g60-ui \
  --yolo-mode off \
  --session-name rc9_demo_yolo_off
