#!/usr/bin/env bash
set -u

cd "$(dirname "$0")/.."
mkdir -p logs/rc10_5 reports/rc10_5/product_pages reports/rc10_5/web_preview
STATUS=0

echo "RC10_5_STEP_START name=compile"
.venv/bin/python -m compileall \
  src/visionguard/ui \
  src/visionguard/web \
  src/visionguard/readiness \
  src/visionguard/voice \
  scripts/visionguard_rc10_5_visual_showcase.py \
  scripts/make_rc10_5_showcase_contact_sheet.py \
  | tee logs/rc10_5/compile_rc10_5.txt
CODE=${PIPESTATUS[0]}
echo "RC10_5_STEP_DONE name=compile exit_code=${CODE}"
if [ "$CODE" -ne 0 ]; then STATUS=1; fi

echo "RC10_5_STEP_START name=showcase"
.venv/bin/python scripts/visionguard_rc10_5_visual_showcase.py \
  --mode demo \
  --headless \
  --seconds 3 \
  --out-dir reports/rc10_5/product_pages \
  --window-width 1920 \
  --window-height 1080 \
  | tee logs/rc10_5/product_showcase.txt
CODE=${PIPESTATUS[0]}
echo "RC10_5_STEP_DONE name=showcase exit_code=${CODE}"
if [ "$CODE" -ne 0 ]; then STATUS=1; fi

echo "RC10_5_STEP_START name=contact"
.venv/bin/python scripts/make_rc10_5_showcase_contact_sheet.py \
  --input-dir reports/rc10_5/product_pages \
  --out reports/rc10_5/rc10_5_product_contact_sheet.png \
  | tee logs/rc10_5/contact_sheet.txt
CODE=${PIPESTATUS[0]}
echo "RC10_5_STEP_DONE name=contact exit_code=${CODE}"
if [ "$CODE" -ne 0 ]; then STATUS=1; fi

PORT="${RC10_5_PORT:-8015}"
.venv/bin/python scripts/visionguard_rc10_4_web_dashboard.py \
  --host 127.0.0.1 \
  --port "$PORT" \
  --mode demo \
  > logs/rc10_5/web_dashboard_smoke.txt 2>&1 &
PID=$!
sleep 2

for name in state health readiness voice; do
  curl -s "http://127.0.0.1:${PORT}/api/${name}" > "reports/rc10_5/api_${name}_preview.json"
  python3 -m json.tool "reports/rc10_5/api_${name}_preview.json" > "logs/rc10_5/api_${name}_preview.txt"
  CODE=$?
  echo "RC10_5_API_DONE name=${name} exit_code=${CODE} path=reports/rc10_5/api_${name}_preview.json"
  if [ "$CODE" -ne 0 ]; then STATUS=1; fi
done

kill "$PID" >/dev/null 2>&1 || true
wait "$PID" >/dev/null 2>&1 || true

cp web_static/rc10_5/index.html reports/rc10_5/web_preview/index.html
cp web_static/rc10_5/style.css reports/rc10_5/web_preview/style.css
cp web_static/rc10_5/app.js reports/rc10_5/web_preview/app.js
python3 - <<'PY'
from pathlib import Path
p = Path("reports/rc10_5/web_preview/index.html")
text = p.read_text(encoding="utf-8")
text = text.replace('href="/static/style.css"', 'href="./style.css"')
text = text.replace('src="/static/app.js"', 'src="./app.js"')
p.write_text(text, encoding="utf-8")
PY

if [ "$STATUS" -eq 0 ] && [ -s reports/rc10_5/rc10_5_product_contact_sheet.png ]; then
  echo "RC10_5_VISUAL_ACCEPTANCE_PASS"
else
  echo "RC10_5_VISUAL_ACCEPTANCE_FAIL"
fi
exit "$STATUS"
