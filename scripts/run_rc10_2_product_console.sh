#!/usr/bin/env bash
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
mkdir -p logs/rc10_2 reports/rc10_2/product_console_screens
.venv/bin/python scripts/visionguard_rc10_2_product_console.py \
  --mode demo \
  --headless \
  --seconds 3 \
  --page overview \
  --window-width 1920 \
  --window-height 1080 \
  --save-screenshots-dir reports/rc10_2/product_console_screens \
  --screenshot-every-sec 1 \
  | tee logs/rc10_2/run_rc10_2_product_console.txt
