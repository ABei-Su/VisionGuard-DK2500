#!/usr/bin/env bash
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
mkdir -p logs/rc10_3 reports/rc10_3
STATUS="PASS"
bash scripts/run_rc10_3_visual_acceptance.sh | tee logs/rc10_3/run_visual_acceptance.txt
grep -q "RC10_3_VISUAL_ACCEPTANCE_PASS" logs/rc10_3/run_visual_acceptance.txt || STATUS="FAIL"
bash scripts/run_rc10_3_readiness_check.sh | tee logs/rc10_3/run_readiness_check.txt
grep -q "RC10_3_READINESS_CHECK_PASS" logs/rc10_3/run_readiness_check.txt || STATUS="FAIL"
.venv/bin/python scripts/visionguard_rc10_3_status_report.py | tee logs/rc10_3/status_report.txt
if [ "$STATUS" = "PASS" ]; then echo "RC10_3_FULL_SHOWCASE_PASS"; else echo "RC10_3_FULL_SHOWCASE_FAIL"; fi
exit 0
