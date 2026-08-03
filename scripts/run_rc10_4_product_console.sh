#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
mkdir -p reports/rc10_4/product_console_screens logs/rc10_4
.venv/bin/python scripts/visionguard_rc10_4_product_console.py \
  --mode demo \
  --page overview \
  --window-width 1920 \
  --window-height 1080 \
  --save-screenshots-dir reports/rc10_4/product_console_screens \
  --screenshot-every-sec 1 \
  "$@"
