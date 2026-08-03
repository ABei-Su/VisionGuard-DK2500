#!/usr/bin/env bash
set -u
cd /home/su/桌面/visionguard || exit 1

.venv/bin/python scripts/visionguard_rc10_product_console.py \
  --mode live \
  --window-width 1920 \
  --window-height 1080 \
  --page overview \
  --enable-cameras \
  --enable-lidar \
  --enable-h30-ui \
  --enable-g60-ui \
  --yolo-mode real \
  --yolo-device AUTO \
  --prefer-int8

