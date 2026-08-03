#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
PY="${PY:-.venv/bin/python}"
mkdir -p logs/rc12 reports/rc12 reports/rc12/web_preview
STATUS=0

"$PY" -m compileall \
  src/visionguard/ui src/visionguard/web src/visionguard/ops src/visionguard/readiness src/visionguard/voice src/visionguard/reporting \
  scripts/visionguard_rc12_product_console.py scripts/visionguard_rc12_web_dashboard.py scripts/visionguard_rc12_visual_showcase.py scripts/make_rc12_showcase_contact_sheet.py \
  scripts/visionguard_rc12_event_timeline.py scripts/visionguard_rc12_readiness_matrix.py scripts/visionguard_rc12_voice_workbench.py scripts/visionguard_rc12_showcase_report.py \
  > logs/rc12/compile_rc12.txt 2>&1 || STATUS=1

"$PY" scripts/visionguard_rc12_visual_showcase.py --mode demo --headless --seconds 1 --out-dir reports/rc12/product_pages --window-width 1920 --window-height 1080 \
  > logs/rc12/product_showcase.txt 2>&1 || STATUS=1
"$PY" scripts/make_rc12_showcase_contact_sheet.py --input-dir reports/rc12/product_pages --out reports/rc12/rc12_product_contact_sheet.png \
  > logs/rc12/contact_sheet.txt 2>&1 || STATUS=1

cp web_static/rc12/style.css reports/rc12/web_preview/style.css
cp web_static/rc12/app.js reports/rc12/web_preview/app.js
sed 's#href="/static/style.css"#href="./style.css"#; s#src="/static/app.js"#src="./app.js"#' web_static/rc12/index.html > reports/rc12/web_preview/index.html

if [ "$STATUS" -eq 0 ]; then
  echo "RC12_VISUAL_ACCEPTANCE_PASS"
else
  echo "RC12_VISUAL_ACCEPTANCE_FAIL"
fi
exit "$STATUS"

