#!/usr/bin/env bash
set -u

cd "$(dirname "$0")/.."
mkdir -p logs/rc10_4 reports/rc10_4/web_preview

PORT="${RC10_4_PORT:-8014}"
STATUS=0

.venv/bin/python scripts/visionguard_rc10_4_web_dashboard.py \
  --host 127.0.0.1 \
  --port "$PORT" \
  --mode demo \
  > logs/rc10_4/web_dashboard_smoke.txt 2>&1 &
PID=$!
sleep 2

for name in state health readiness voice; do
  echo "RC10_4_WEB_API_START name=${name}"
  curl -s "http://127.0.0.1:${PORT}/api/${name}" > "reports/rc10_4/api_${name}_preview.json"
  python3 -m json.tool "reports/rc10_4/api_${name}_preview.json" > "logs/rc10_4/api_${name}_preview.txt"
  CODE=$?
  echo "RC10_4_WEB_API_DONE name=${name} exit_code=${CODE} path=reports/rc10_4/api_${name}_preview.json"
  if [ "$CODE" -ne 0 ]; then STATUS=1; fi
done

kill "$PID" >/dev/null 2>&1 || true
wait "$PID" >/dev/null 2>&1 || true

cp web_static/rc10_4/index.html reports/rc10_4/web_preview/index.html
cp web_static/rc10_4/style.css reports/rc10_4/web_preview/style.css
cp web_static/rc10_4/app.js reports/rc10_4/web_preview/app.js
python3 - <<'PY'
from pathlib import Path
p = Path("reports/rc10_4/web_preview/index.html")
text = p.read_text(encoding="utf-8")
text = text.replace('href="/static/style.css"', 'href="./style.css"')
text = text.replace('src="/static/app.js"', 'src="./app.js"')
p.write_text(text, encoding="utf-8")
PY

if [ "$STATUS" -eq 0 ]; then
  echo "RC10_4_WEB_SMOKE_PASS preview=reports/rc10_4/web_preview/index.html"
else
  echo "RC10_4_WEB_SMOKE_FAIL"
fi
exit "$STATUS"
