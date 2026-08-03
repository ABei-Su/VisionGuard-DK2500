#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
PY="${PY:-.venv/bin/python}"
mkdir -p logs/rc12 reports/rc12
STATUS=0

bash scripts/run_rc12_visual_acceptance.sh > logs/rc12/run_visual_acceptance.txt 2>&1 || STATUS=1

"$PY" scripts/visionguard_rc12_readiness_matrix.py > logs/rc12/readiness_matrix.txt 2>&1 || STATUS=1
"$PY" scripts/visionguard_rc12_voice_workbench.py --port /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 --seconds 2 --read-only \
  > logs/rc12/voice_workbench.txt 2>&1 || STATUS=1
"$PY" scripts/visionguard_rc12_showcase_report.py --out-md reports/rc12/rc12_showcase_report.md --out-json reports/rc12/rc12_showcase_report.json \
  > logs/rc12/showcase_report.txt 2>&1 || STATUS=1

"$PY" scripts/visionguard_rc12_web_dashboard.py --host 127.0.0.1 --port 8016 --mode demo \
  > logs/rc12/web_dashboard_smoke.txt 2>&1 &
SERVER_PID=$!
sleep 2
for api in state health readiness voice performance; do
  curl -s "http://127.0.0.1:8016/api/${api}" > "reports/rc12/api_${api}_preview.json" || STATUS=1
  python3 -m json.tool "reports/rc12/api_${api}_preview.json" > "logs/rc12/api_${api}_preview.txt" 2>/dev/null || STATUS=1
done
curl -I "http://127.0.0.1:8016/?lite=1&fps=1" > logs/rc12/lite_mode_headers.txt 2>&1 || STATUS=1
kill "$SERVER_PID" >/dev/null 2>&1 || true
wait "$SERVER_PID" >/dev/null 2>&1 || true

if [ "$STATUS" -eq 0 ]; then
  echo "RC12_FULL_SHOWCASE_PASS"
else
  echo "RC12_FULL_SHOWCASE_WARN"
fi
exit 0

