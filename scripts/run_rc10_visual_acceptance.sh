#!/usr/bin/env bash
# RC10.1 visual acceptance smoke test.
# Display/export only: no alerts, no STM32 control, no voice commands.

set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

mkdir -p logs/rc10_1 reports/rc10_1 reports/rc10_1/product_pages reports/rc10_1/web_static_preview

STATUS="PASS"

mark_warn() {
  if [ "$STATUS" = "PASS" ]; then
    STATUS="WARN"
  fi
}

mark_fail() {
  STATUS="FAIL"
}

run_step() {
  local name="$1"
  shift
  echo "RC10_1_STEP_START name=$name"
  "$@"
  local code=$?
  echo "RC10_1_STEP_DONE name=$name exit_code=$code"
  if [ "$code" -ne 0 ]; then
    mark_fail
  fi
  return 0
}

run_step compile .venv/bin/python -m compileall \
  src/visionguard/ui \
  src/visionguard/web \
  src/visionguard/demo \
  src/visionguard/ml \
  src/visionguard/voice \
  scripts/visionguard_rc10_product_console.py \
  scripts/visionguard_rc10_web_dashboard.py \
  scripts/visionguard_rc10_visual_showcase.py \
  scripts/make_rc10_showcase_contact_sheet.py

run_step showcase .venv/bin/python scripts/visionguard_rc10_visual_showcase.py \
  --mode demo \
  --headless \
  --seconds 2 \
  --out-dir reports/rc10_1/product_pages \
  --window-width 1920 \
  --window-height 1080

run_step contact_sheet .venv/bin/python scripts/make_rc10_showcase_contact_sheet.py \
  --input-dir reports/rc10_1/product_pages \
  --out reports/rc10_1/rc10_1_product_contact_sheet.png

SERVER_LOG="logs/rc10_1/visual_acceptance_web_server.txt"
.venv/bin/python scripts/visionguard_rc10_web_dashboard.py \
  --host 127.0.0.1 \
  --port 8011 \
  --mode demo \
  > "$SERVER_LOG" 2>&1 &
SERVER_PID=$!
sleep 2

if curl -s http://127.0.0.1:8011/api/state > reports/rc10_1/api_state_preview.json; then
  python3 -m json.tool reports/rc10_1/api_state_preview.json > /tmp/rc10_1_state_check.json 2>/dev/null || mark_fail
  head -c 1000 reports/rc10_1/api_state_preview.json > logs/rc10_1/api_state_preview.txt
  echo "RC10_1_API_STATE_OK path=reports/rc10_1/api_state_preview.json"
else
  echo "RC10_1_API_STATE_FAIL"
  mark_fail
fi

if curl -s http://127.0.0.1:8011/api/health > reports/rc10_1/api_health_preview.json; then
  python3 -m json.tool reports/rc10_1/api_health_preview.json > /tmp/rc10_1_health_check.json 2>/dev/null || mark_fail
  head -c 1000 reports/rc10_1/api_health_preview.json > logs/rc10_1/api_health_preview.txt
  echo "RC10_1_API_HEALTH_OK path=reports/rc10_1/api_health_preview.json"
else
  echo "RC10_1_API_HEALTH_FAIL"
  mark_fail
fi

kill "$SERVER_PID" >/dev/null 2>&1 || true
wait "$SERVER_PID" >/dev/null 2>&1 || true

cp -r web_static/rc10/* reports/rc10_1/web_static_preview/ 2>/dev/null || mark_warn
cp web_static/rc10/index.html reports/rc10_1/web_preview_index.html 2>/dev/null || mark_warn
echo "RC10_1_WEB_PREVIEW path=reports/rc10_1/web_preview_index.html static=reports/rc10_1/web_static_preview"

if [ "$STATUS" = "PASS" ]; then
  echo "RC10_1_VISUAL_ACCEPTANCE_PASS"
elif [ "$STATUS" = "WARN" ]; then
  echo "RC10_1_VISUAL_ACCEPTANCE_WARN"
else
  echo "RC10_1_VISUAL_ACCEPTANCE_FAIL"
fi

exit 0
