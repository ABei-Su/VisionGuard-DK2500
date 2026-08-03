#!/usr/bin/env bash
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
mkdir -p logs/rc10_3 reports/rc10_3 reports/rc10_3/product_pages reports/rc10_3/web_static_preview
STATUS="PASS"
fail(){ STATUS="FAIL"; }
step(){
  local name="$1"; shift
  echo "RC10_3_STEP_START name=$name"
  "$@"
  local code=$?
  echo "RC10_3_STEP_DONE name=$name exit_code=$code"
  [ "$code" -ne 0 ] && fail
  return 0
}
step compile .venv/bin/python -m compileall \
  src/visionguard/ui src/visionguard/web src/visionguard/readiness src/visionguard/voice src/visionguard/reporting \
  scripts/visionguard_rc10_3_product_console.py scripts/visionguard_rc10_3_visual_showcase.py scripts/make_rc10_3_showcase_contact_sheet.py scripts/visionguard_rc10_3_web_dashboard.py
step showcase .venv/bin/python scripts/visionguard_rc10_3_visual_showcase.py --mode demo --headless --seconds 2 --out-dir reports/rc10_3/product_pages --window-width 1920 --window-height 1080
step contact .venv/bin/python scripts/make_rc10_3_showcase_contact_sheet.py --input-dir reports/rc10_3/product_pages --out reports/rc10_3/rc10_3_product_contact_sheet.png
.venv/bin/python scripts/visionguard_rc10_3_web_dashboard.py --host 127.0.0.1 --port 8013 --mode demo > logs/rc10_3/rc10_3_web_dashboard_smoke.txt 2>&1 &
PID=$!
sleep 2
curl -s http://127.0.0.1:8013/api/state > reports/rc10_3/api_state_preview.json || fail
curl -s http://127.0.0.1:8013/api/health > reports/rc10_3/api_health_preview.json || fail
curl -s http://127.0.0.1:8013/api/readiness > reports/rc10_3/api_readiness_preview.json || fail
curl -s http://127.0.0.1:8013/api/voice > reports/rc10_3/api_voice_preview.json || fail
python3 -m json.tool reports/rc10_3/api_state_preview.json >/tmp/rc10_3_state.json 2>/dev/null || fail
python3 -m json.tool reports/rc10_3/api_health_preview.json >/tmp/rc10_3_health.json 2>/dev/null || fail
python3 -m json.tool reports/rc10_3/api_readiness_preview.json >/tmp/rc10_3_readiness.json 2>/dev/null || fail
python3 -m json.tool reports/rc10_3/api_voice_preview.json >/tmp/rc10_3_voice.json 2>/dev/null || fail
kill "$PID" >/dev/null 2>&1 || true
wait "$PID" >/dev/null 2>&1 || true
cp -r web_static/rc10/* reports/rc10_3/web_static_preview/ 2>/dev/null || fail
cp web_static/rc10/index.html reports/rc10_3/web_preview_index.html 2>/dev/null || fail
echo "RC10_3_API_STATE_OK path=reports/rc10_3/api_state_preview.json"
echo "RC10_3_API_HEALTH_OK path=reports/rc10_3/api_health_preview.json"
echo "RC10_3_API_READINESS_OK path=reports/rc10_3/api_readiness_preview.json"
echo "RC10_3_API_VOICE_OK path=reports/rc10_3/api_voice_preview.json"
if [ "$STATUS" = "PASS" ]; then echo "RC10_3_VISUAL_ACCEPTANCE_PASS"; else echo "RC10_3_VISUAL_ACCEPTANCE_FAIL"; fi
exit 0
