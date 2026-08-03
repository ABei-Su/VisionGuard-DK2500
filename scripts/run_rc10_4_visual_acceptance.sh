#!/usr/bin/env bash
set -u

cd "$(dirname "$0")/.."
mkdir -p logs/rc10_4 reports/rc10_4/product_pages

STATUS=0

echo "RC10_4_STEP_START name=compile"
.venv/bin/python -m compileall \
  src/visionguard/ui \
  src/visionguard/web \
  src/visionguard/readiness \
  src/visionguard/voice \
  src/visionguard/reporting \
  scripts/visionguard_rc10_4_product_console.py \
  scripts/visionguard_rc10_4_visual_showcase.py \
  scripts/make_rc10_4_showcase_contact_sheet.py \
  scripts/visionguard_rc10_4_web_dashboard.py \
  scripts/visionguard_rc10_4_readiness_check.py \
  scripts/visionguard_rc10_4_voice_probe.py \
  scripts/visionguard_rc10_4_status_report.py \
  | tee logs/rc10_4/compile_rc10_4.txt
CODE=${PIPESTATUS[0]}
echo "RC10_4_STEP_DONE name=compile exit_code=${CODE}"
if [ "$CODE" -ne 0 ]; then STATUS=1; fi

echo "RC10_4_STEP_START name=showcase"
.venv/bin/python scripts/visionguard_rc10_4_visual_showcase.py \
  --mode demo \
  --headless \
  --seconds 3 \
  --out-dir reports/rc10_4/product_pages \
  --window-width 1920 \
  --window-height 1080 \
  | tee logs/rc10_4/product_showcase.txt
CODE=${PIPESTATUS[0]}
echo "RC10_4_STEP_DONE name=showcase exit_code=${CODE}"
if [ "$CODE" -ne 0 ]; then STATUS=1; fi

echo "RC10_4_STEP_START name=contact"
.venv/bin/python scripts/make_rc10_4_showcase_contact_sheet.py \
  --input-dir reports/rc10_4/product_pages \
  --out reports/rc10_4/rc10_4_product_contact_sheet.png \
  | tee logs/rc10_4/contact_sheet.txt
CODE=${PIPESTATUS[0]}
echo "RC10_4_STEP_DONE name=contact exit_code=${CODE}"
if [ "$CODE" -ne 0 ]; then STATUS=1; fi

if [ -s reports/rc10_4/rc10_4_product_contact_sheet.png ] && [ "$STATUS" -eq 0 ]; then
  echo "RC10_4_VISUAL_ACCEPTANCE_PASS"
else
  echo "RC10_4_VISUAL_ACCEPTANCE_FAIL"
fi
exit "$STATUS"
