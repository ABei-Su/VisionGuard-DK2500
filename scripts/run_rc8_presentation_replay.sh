#!/usr/bin/env bash
set -u
cd /home/su/桌面/visionguard
mkdir -p logs/rc8 reports/rc8/replay_presentation_screens
LATEST_CSV=$(ls -t recordings/rc8/*.csv recordings/rc7/*.csv recordings/rc6/*.csv 2>/dev/null | head -n 1)
if [ -z "${LATEST_CSV:-}" ]; then
  echo "RC8_REPLAY_LATEST_FAIL reason=no_recording_csv_found"
  exit 1
fi
echo "LATEST_CSV=$LATEST_CSV"
.venv/bin/python scripts/visionguard_rc8_live_console.py \
  --mode replay \
  --replay-csv "$LATEST_CSV" \
  --page overview \
  --ui-mode presentation \
  --seconds 10 \
  --window-width 1600 \
  --window-height 900 \
  --save-screenshots-dir reports/rc8/replay_presentation_screens \
  --screenshot-every-sec 1
