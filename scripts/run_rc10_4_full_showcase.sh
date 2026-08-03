#!/usr/bin/env bash
set -u

cd "$(dirname "$0")/.."
mkdir -p logs/rc10_4 reports/rc10_4
STATUS=0

bash scripts/run_rc10_4_visual_acceptance.sh | tee logs/rc10_4/run_visual_acceptance.txt
CODE=${PIPESTATUS[0]}
if [ "$CODE" -ne 0 ]; then STATUS=1; fi

bash scripts/run_rc10_4_web_smoke.sh | tee logs/rc10_4/run_web_smoke.txt
CODE=${PIPESTATUS[0]}
if [ "$CODE" -ne 0 ]; then STATUS=1; fi

bash scripts/run_rc10_4_readiness_voice_check.sh | tee logs/rc10_4/run_readiness_voice_check.txt
CODE=${PIPESTATUS[0]}
if [ "$CODE" -ne 0 ]; then STATUS=1; fi

if [ "$STATUS" -eq 0 ]; then
  echo "RC10_4_FULL_SHOWCASE_PASS"
else
  echo "RC10_4_FULL_SHOWCASE_FAIL"
fi
exit "$STATUS"
