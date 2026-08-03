#!/usr/bin/env bash
set -u
cd /home/su/桌面/visionguard
mkdir -p logs/rc9 reports/rc9
.venv/bin/python scripts/visionguard_rc9_stability_test.py \
  --minutes 10 \
  --headless \
  --enable-cameras \
  --enable-lidar \
  --enable-h30-ui \
  --enable-g60-ui \
  --yolo-mode real \
  --profile-latency
