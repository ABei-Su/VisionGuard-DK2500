#!/usr/bin/env bash
# RC10.2 visual acceptance. No alerts, no STM32 control, no voice commands.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

mkdir -p logs/rc10_2 reports/rc10_2 reports/rc10_2/product_pages reports/rc10_2/web_static_preview
STATUS="PASS"
warn(){ [ "$STATUS" = "PASS" ] && STATUS="WARN"; }
fail(){ STATUS="FAIL"; }
step(){
  local name="$1"; shift
  echo "RC10_2_STEP_START name=$name"
  "$@"
  local code=$?
  echo "RC10_2_STEP_DONE name=$name exit_code=$code"
  [ "$code" -ne 0 ] && fail
  return 0
}

step compile .venv/bin/python -m compileall \
  src/visionguard/ui \
  src/visionguard/web \
  src/visionguard/demo \
  src/visionguard/ml \
  src/visionguard/voice \
  scripts/visionguard_rc10_2_product_console.py \
  scripts/visionguard_rc10_2_visual_showcase.py \
  scripts/make_rc10_2_showcase_contact_sheet.py \
  scripts/visionguard_rc10_2_web_dashboard.py \
  scripts/visionguard_rc10_2_voice_probe.py \
  scripts/visionguard_rc10_2_status_report.py

step showcase .venv/bin/python scripts/visionguard_rc10_2_visual_showcase.py \
  --mode demo \
  --headless \
  --seconds 2 \
  --out-dir reports/rc10_2/product_pages \
  --window-width 1920 \
  --window-height 1080

step contact_sheet .venv/bin/python scripts/make_rc10_2_showcase_contact_sheet.py \
  --input-dir reports/rc10_2/product_pages \
  --out reports/rc10_2/rc10_2_product_contact_sheet.png

SERVER_LOG="logs/rc10_2/rc10_2_web_dashboard_smoke.txt"
.venv/bin/python scripts/visionguard_rc10_2_web_dashboard.py \
  --host 127.0.0.1 \
  --port 8012 \
  --mode demo \
  > "$SERVER_LOG" 2>&1 &
PID=$!
sleep 2

if curl -s http://127.0.0.1:8012/api/state > reports/rc10_2/api_state_preview.json; then
  python3 -m json.tool reports/rc10_2/api_state_preview.json >/tmp/rc10_2_state_check.json 2>/dev/null || fail
  head -c 1000 reports/rc10_2/api_state_preview.json > logs/rc10_2/api_state_preview.txt
  echo "RC10_2_API_STATE_OK path=reports/rc10_2/api_state_preview.json"
else
  echo "RC10_2_API_STATE_FAIL"
  fail
fi

if curl -s http://127.0.0.1:8012/api/health > reports/rc10_2/api_health_preview.json; then
  python3 -m json.tool reports/rc10_2/api_health_preview.json >/tmp/rc10_2_health_check.json 2>/dev/null || fail
  head -c 1000 reports/rc10_2/api_health_preview.json > logs/rc10_2/api_health_preview.txt
  echo "RC10_2_API_HEALTH_OK path=reports/rc10_2/api_health_preview.json"
else
  echo "RC10_2_API_HEALTH_FAIL"
  fail
fi

kill "$PID" >/dev/null 2>&1 || true
wait "$PID" >/dev/null 2>&1 || true

cp -r web_static/rc10/* reports/rc10_2/web_static_preview/ 2>/dev/null || warn
cp web_static/rc10/index.html reports/rc10_2/web_preview_index.html 2>/dev/null || warn
echo "RC10_2_WEB_PREVIEW path=reports/rc10_2/web_preview_index.html static=reports/rc10_2/web_static_preview"

step voice_readonly .venv/bin/python scripts/visionguard_rc10_2_voice_probe.py \
  --seconds 5 \
  --read-only \
  --out-json reports/rc10_2/voice_module_status.json \
  --out-md reports/rc10_2/voice_module_status.md

step status_report .venv/bin/python scripts/visionguard_rc10_2_status_report.py \
  --out-json reports/rc10_2/rc10_2_status_report.json \
  --out-md reports/rc10_2/rc10_2_status_report.md

if [ "$STATUS" = "PASS" ]; then
  echo "RC10_2_VISUAL_ACCEPTANCE_PASS"
elif [ "$STATUS" = "WARN" ]; then
  echo "RC10_2_VISUAL_ACCEPTANCE_WARN"
else
  echo "RC10_2_VISUAL_ACCEPTANCE_FAIL"
fi
exit 0
