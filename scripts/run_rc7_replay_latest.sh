#!/usr/bin/env bash
set -euo pipefail
cd /home/su/桌面/visionguard
LATEST_CSV=""
if ls recordings/rc7/*.csv >/dev/null 2>&1; then
  LATEST_CSV=$(ls -t recordings/rc7/*.csv | head -n 1)
elif ls recordings/rc6/*.csv >/dev/null 2>&1; then
  LATEST_CSV=$(ls -t recordings/rc6/*.csv | head -n 1)
else
  echo "NO_REPLAY_CSV_FOUND"
  exit 1
fi
echo "LATEST_CSV=$LATEST_CSV"
.venv/bin/python scripts/visionguard_rc7_multiview_console.py \
  --mode replay \
  --replay-csv "$LATEST_CSV" \
  --page overview \
  --ui-mode full \
  --seconds "${RC7_REPLAY_SECONDS:-10}"
