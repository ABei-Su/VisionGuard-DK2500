#!/usr/bin/env bash
set -u
cd /home/su/桌面/visionguard
mkdir -p logs/rc6_2 reports/rc6_2

echo "[1/4] RC6 health check"
.venv/bin/python scripts/visionguard_rc6_health_check.py \
  --seconds 10 \
  --out reports/rc6_2/rc6_health_check.json \
  | tee logs/rc6_2/diag_health_check.txt
health_rc=${PIPESTATUS[0]}
if [ "$health_rc" -ne 0 ]; then
  echo "health_check_status=WARNING_OR_FAIL rc=$health_rc"
fi

echo "[2/4] Find latest RC6 CSV"
LATEST_CSV=""
if ls recordings/rc6/*.csv >/dev/null 2>&1; then
  LATEST_CSV=$(ls -t recordings/rc6/*.csv | head -n 1)
  echo "LATEST_CSV=$LATEST_CSV" | tee reports/rc6_2/latest_csv.txt
else
  echo "NO_RC6_CSV_FOUND" | tee reports/rc6_2/latest_csv.txt
fi

if [ -n "$LATEST_CSV" ]; then
  echo "[3/4] Analyze latest CSV"
  .venv/bin/python scripts/analyze_rc6_recording.py \
    --csv "$LATEST_CSV" \
    --out-dir reports/rc6_2 \
    --print-summary \
    --export-json \
    --export-md \
    | tee logs/rc6_2/diag_analyze_latest.txt
  echo "[4/4] Replay latest CSV headless"
  .venv/bin/python scripts/replay_rc6_recording.py \
    --csv "$LATEST_CSV" \
    --headless \
    --ui-mode full \
    --seconds 20 \
    | tee logs/rc6_2/diag_replay_latest.txt
else
  echo "Skipping analyze/replay because no RC6 CSV exists."
fi

echo "NEXT_STEPS: if G60 is indoor no-fix, move antenna outdoors and run scripts/g60_fix_watch.py before field fusion tests."
echo "NEXT_STEPS: LiDAR indoor DANGER can be caused by close lab returns; RC6.2 does not add self-mask or threshold changes."
