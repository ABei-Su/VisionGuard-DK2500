#!/usr/bin/env bash
set -u
cd /home/su/桌面/visionguard || exit 1

mkdir -p logs/rc10 reports/rc10 reports/rc10/product_console_screens web_static/rc10
status=0
warn=0

run_step() {
  name="$1"
  shift
  echo "RC10_STEP_START name=$name"
  "$@"
  rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "RC10_STEP_PASS name=$name"
  else
    echo "RC10_STEP_WARN name=$name rc=$rc"
    warn=1
  fi
}

run_step compile .venv/bin/python -m compileall \
  src/visionguard/ui src/visionguard/web src/visionguard/demo src/visionguard/ml src/visionguard/voice \
  scripts/visionguard_rc10_product_console.py scripts/visionguard_rc10_web_dashboard.py \
  scripts/visionguard_rc10_demo_mode.py scripts/visionguard_rc10_generate_demo_dataset.py \
  scripts/visionguard_rc10_ml_scaffold_check.py scripts/visionguard_rc10_voice_readonly_bridge.py

run_step product_console .venv/bin/python scripts/visionguard_rc10_product_console.py \
  --mode demo --headless --seconds 3 --page overview --window-width 1920 --window-height 1080 \
  --save-screenshots-dir reports/rc10/product_console_screens --screenshot-every-sec 1

echo "RC10_STEP_START name=web_live_smoke"
.venv/bin/python scripts/visionguard_rc10_web_dashboard.py --host 127.0.0.1 --port 8010 --mode demo > logs/rc10/full_demo_web_live.log 2>&1 &
web_pid=$!
sleep 2
if curl -s http://127.0.0.1:8010/api/state > logs/rc10/full_demo_api_state.json && curl -s http://127.0.0.1:8010/api/health > logs/rc10/full_demo_api_health.json; then
  echo "RC10_STEP_PASS name=web_live_smoke"
else
  echo "RC10_STEP_WARN name=web_live_smoke"
  warn=1
fi
kill "$web_pid" >/dev/null 2>&1 || true
wait "$web_pid" >/dev/null 2>&1 || true

run_step demo_dataset .venv/bin/python scripts/visionguard_rc10_generate_demo_dataset.py \
  --scenario fusion_danger_demo --seconds 5 --out-root datasets/visionguard/demo_sessions

run_step ml_scaffold .venv/bin/python scripts/visionguard_rc10_ml_scaffold_check.py \
  --datasets-root datasets/visionguard --out-md reports/rc10/ml_readiness_report.md --out-json reports/rc10/ml_readiness_report.json

run_step voice_readonly .venv/bin/python scripts/visionguard_rc10_voice_readonly_bridge.py \
  --port /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 --seconds 2 --read-only

if [ "$status" -ne 0 ]; then
  echo "RC10_FULL_INDOOR_DEMO_FAIL"
  exit 1
fi
if [ "$warn" -ne 0 ]; then
  echo "RC10_FULL_INDOOR_DEMO_WARN"
else
  echo "RC10_FULL_INDOOR_DEMO_PASS"
fi
