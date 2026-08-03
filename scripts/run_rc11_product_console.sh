#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
mkdir -p reports/rc11/product_console_screens logs/rc11
.venv/bin/python scripts/visionguard_rc11_product_console.py --mode demo --page overview --window-width 1920 --window-height 1080 --save-screenshots-dir reports/rc11/product_console_screens --screenshot-every-sec 1 "$@"
