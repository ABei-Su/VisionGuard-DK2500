#!/usr/bin/env bash
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
mkdir -p logs/rc10_3 reports/rc10_3
STATUS="PASS"
run(){
  local name="$1"; shift
  echo "RC10_3_READINESS_STEP_START name=$name"
  "$@"
  local code=$?
  echo "RC10_3_READINESS_STEP_DONE name=$name exit_code=$code"
  [ "$code" -ne 0 ] && STATUS="FAIL"
}
run field .venv/bin/python scripts/visionguard_rc10_3_field_readiness_check.py
run dataset .venv/bin/python scripts/visionguard_rc10_3_dataset_readiness_check.py
run ml .venv/bin/python scripts/visionguard_rc10_3_ml_readiness_check.py
run voice .venv/bin/python scripts/visionguard_rc10_3_voice_probe.py --read-only --seconds 5
run report .venv/bin/python scripts/visionguard_rc10_3_status_report.py
if [ "$STATUS" = "PASS" ]; then
  echo "RC10_3_READINESS_CHECK_PASS"
else
  echo "RC10_3_READINESS_CHECK_FAIL"
fi
exit 0
