#!/usr/bin/env bash
set -euo pipefail
cd /home/su/桌面/visionguard
.venv/bin/python scripts/visionguard_operator_ui_rc6.py \
  --seconds 60 \
  --yolo-mode off \
  --ui-mode full \
  --lidar-port /dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0 \
  --lidar-baud 230400 \
  --enable-h30-ui \
  --enable-h30-shadow-risk \
  --enable-h30-fusion \
  --h30-port /dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00 \
  --h30-baud 460800 \
  --enable-g60-ui \
  --enable-g60-shadow-context \
  --enable-g60-fusion \
  --g60-port /dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00 \
  --g60-baud 9600
