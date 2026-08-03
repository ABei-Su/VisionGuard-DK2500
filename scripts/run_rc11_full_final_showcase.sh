#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
mkdir -p logs/rc11 reports/rc11
STATUS=0
bash scripts/run_rc11_visual_acceptance.sh | tee logs/rc11/run_visual_acceptance.txt
CODE=${PIPESTATUS[0]}; [ "$CODE" -eq 0 ] || STATUS=1
bash scripts/run_rc11_readiness_check.sh | tee logs/rc11/run_readiness_check.txt
CODE=${PIPESTATUS[0]}; [ "$CODE" -eq 0 ] || STATUS=1
bash scripts/run_rc11_voice_probe.sh | tee logs/rc11/run_voice_probe.txt
CODE=${PIPESTATUS[0]}; [ "$CODE" -eq 0 ] || STATUS=1
PORT="${RC11_PORT:-8015}"
.venv/bin/python scripts/visionguard_rc11_web_dashboard.py --host 127.0.0.1 --port "$PORT" --mode demo > logs/rc11/web_dashboard_smoke.txt 2>&1 &
PID=$!
sleep 2
for name in state health readiness voice truthfulness performance; do
  curl -s "http://127.0.0.1:${PORT}/api/${name}" > "reports/rc11/api_${name}_preview.json"
  python3 -m json.tool "reports/rc11/api_${name}_preview.json" > "logs/rc11/api_${name}_preview.txt"
  CODE=$?; echo "RC11_API_DONE name=${name} exit_code=${CODE} path=reports/rc11/api_${name}_preview.json"
  [ "$CODE" -eq 0 ] || STATUS=1
done
kill "$PID" >/dev/null 2>&1 || true
wait "$PID" >/dev/null 2>&1 || true
.venv/bin/python scripts/visionguard_rc11_final_report.py --out-md reports/rc11/rc11_final_report.md --out-json reports/rc11/rc11_final_report.json | tee -a logs/rc11/final_report.txt
CODE=${PIPESTATUS[0]}; [ "$CODE" -eq 0 ] || STATUS=1
if [ "$STATUS" -eq 0 ]; then echo RC11_FULL_FINAL_SHOWCASE_PASS; else echo RC11_FULL_FINAL_SHOWCASE_FAIL; fi
exit "$STATUS"
