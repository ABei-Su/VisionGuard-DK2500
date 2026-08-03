#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
mkdir -p logs/rc11 reports/rc11/product_pages reports/rc11/web_preview
STATUS=0
.venv/bin/python -m compileall \
  src/visionguard/ui src/visionguard/web src/visionguard/readiness src/visionguard/voice src/visionguard/reporting \
  scripts/visionguard_rc11_product_console.py scripts/visionguard_rc11_visual_showcase.py scripts/make_rc11_showcase_contact_sheet.py scripts/visionguard_rc11_web_dashboard.py \
  scripts/visionguard_rc11_field_readiness_check.py scripts/visionguard_rc11_dataset_readiness_check.py scripts/visionguard_rc11_annotation_readiness_check.py scripts/visionguard_rc11_training_readiness_check.py scripts/visionguard_rc11_eval_readiness_check.py scripts/visionguard_rc11_voice_probe.py scripts/visionguard_rc11_final_report.py \
  | tee logs/rc11/compile_rc11.txt
CODE=${PIPESTATUS[0]}; [ "$CODE" -eq 0 ] || STATUS=1
.venv/bin/python scripts/visionguard_rc11_visual_showcase.py --mode demo --headless --seconds 3 --out-dir reports/rc11/product_pages --window-width 1920 --window-height 1080 | tee logs/rc11/product_showcase.txt
CODE=${PIPESTATUS[0]}; [ "$CODE" -eq 0 ] || STATUS=1
.venv/bin/python scripts/make_rc11_showcase_contact_sheet.py --input-dir reports/rc11/product_pages --out reports/rc11/rc11_product_contact_sheet.png | tee logs/rc11/contact_sheet.txt
CODE=${PIPESTATUS[0]}; [ "$CODE" -eq 0 ] || STATUS=1
cp web_static/rc11/index.html reports/rc11/web_preview/index.html
cp web_static/rc11/style.css reports/rc11/web_preview/style.css
cp web_static/rc11/app.js reports/rc11/web_preview/app.js
python3 - <<'PY2'
from pathlib import Path
p=Path('reports/rc11/web_preview/index.html')
text=p.read_text(encoding='utf-8').replace('href="/static/style.css"','href="./style.css"').replace('src="/static/app.js"','src="./app.js"')
p.write_text(text, encoding='utf-8')
PY2
if [ "$STATUS" -eq 0 ] && [ -s reports/rc11/rc11_product_contact_sheet.png ]; then echo RC11_VISUAL_ACCEPTANCE_PASS; else echo RC11_VISUAL_ACCEPTANCE_FAIL; fi
exit "$STATUS"
