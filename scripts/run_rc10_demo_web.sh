#!/usr/bin/env bash
set -u
cd /home/su/桌面/visionguard || exit 1

.venv/bin/python scripts/visionguard_rc10_web_dashboard.py \
  --host 0.0.0.0 \
  --port 8008 \
  --mode demo

