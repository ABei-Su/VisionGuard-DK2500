#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
mkdir -p logs/rc11 reports/rc11
STATUS=0
for name in field dataset annotation training eval; do
  .venv/bin/python "scripts/visionguard_rc11_${name}_readiness_check.py" | tee "logs/rc11/${name}_readiness_check.txt"
  CODE=${PIPESTATUS[0]}; [ "$CODE" -eq 0 ] || STATUS=1
done
.venv/bin/python scripts/visionguard_rc11_final_report.py --out-md reports/rc11/rc11_final_report.md --out-json reports/rc11/rc11_final_report.json | tee logs/rc11/final_report.txt
CODE=${PIPESTATUS[0]}; [ "$CODE" -eq 0 ] || STATUS=1
if [ "$STATUS" -eq 0 ]; then echo RC11_READINESS_CHECK_PASS; else echo RC11_READINESS_CHECK_FAIL; fi
exit "$STATUS"
