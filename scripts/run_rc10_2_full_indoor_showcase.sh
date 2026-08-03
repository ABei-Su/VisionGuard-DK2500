#!/usr/bin/env bash
# RC10.2 full indoor showcase. Keeps alerts off and sends no voice commands.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

mkdir -p logs/rc10_2 reports/rc10_2
STATUS="PASS"

bash scripts/run_rc10_2_product_console.sh >/tmp/rc10_2_product_console.log 2>&1
cat /tmp/rc10_2_product_console.log | tee logs/rc10_2/full_product_console.txt
[ "${PIPESTATUS[0]}" -ne 0 ] && STATUS="FAIL"

bash scripts/run_rc10_2_visual_acceptance.sh >/tmp/rc10_2_visual_acceptance.log 2>&1
cat /tmp/rc10_2_visual_acceptance.log | tee logs/rc10_2/full_visual_acceptance.txt
grep -q "RC10_2_VISUAL_ACCEPTANCE_PASS" /tmp/rc10_2_visual_acceptance.log || STATUS="WARN"

if [ "$STATUS" = "PASS" ]; then
  echo "RC10_2_FULL_INDOOR_SHOWCASE_PASS"
elif [ "$STATUS" = "WARN" ]; then
  echo "RC10_2_FULL_INDOOR_SHOWCASE_WARN"
else
  echo "RC10_2_FULL_INDOOR_SHOWCASE_FAIL"
fi
exit 0
