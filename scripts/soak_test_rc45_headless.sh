#!/usr/bin/env bash
set +e
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Run RC4.5 mock and real-fallback headless soak tests."
  echo "Usage: bash scripts/soak_test_rc45_headless.sh [--seconds N]"
  exit 0
fi
SECONDS_RUN=60
if [ "${1:-}" = "--seconds" ]; then SECONDS_RUN="${2:-60}"; fi
ROOT="/home/su/桌面/visionguard"
cd "$ROOT" || exit 1
mkdir -p reports
LOG="reports/rc45_soak_test.log"
JSON="reports/rc45_soak_test.json"
MD="reports/rc45_soak_test.md"
: > "$LOG"
run_case() {
  local name="$1"; shift
  echo "===== $name =====" | tee -a "$LOG"
  "$@" >> "$LOG" 2>&1
  local code=$?
  echo "SOAK_RESULT $name $code" | tee -a "$LOG"
  return $code
}
fail=0
run_case mock .venv/bin/python scripts/visionguard_final_console_rc45_polished.py --headless --seconds "$SECONDS_RUN" --yolo-mode auto --yolo-cameras all --yolo-device NPU --auto-device --class-profile riding --prefer-int8 --usb-imu-enable --usb-imu-mock --gps-enable --gps-mock --voice-probe || fail=$((fail+1))
run_case real_fallback .venv/bin/python scripts/visionguard_final_console_rc45_polished.py --headless --seconds "$SECONDS_RUN" --yolo-mode auto --yolo-cameras all --yolo-device NPU --auto-device --class-profile riding --prefer-int8 --usb-imu-enable --usb-imu-port auto --gps-enable --gps-port auto --voice-probe || fail=$((fail+1))
python3 - "$JSON" "$MD" "$LOG" "$fail" "$SECONDS_RUN" <<'PYSOAK'
import json,re,sys
from pathlib import Path
jp,mp,lp=map(Path,sys.argv[1:4]); fail=int(sys.argv[4]); seconds=float(sys.argv[5]); log=lp.read_text(encoding='utf-8',errors='replace')
results=[{'name':n,'exit_code':int(c),'status':'PASS' if c=='0' else 'FAIL'} for n,c in re.findall(r'SOAK_RESULT\s+(\S+)\s+(\d+)',log)]
p={'overall':'PASS' if fail==0 else 'FAIL','seconds_per_case':seconds,'results':results}
jp.write_text(json.dumps(p,indent=2,ensure_ascii=False),encoding='utf-8'); mp.write_text('# RC4.5 Soak Test\n\nOverall: **'+p['overall']+'**\n\n'+'\n'.join(f"- {r['name']}: {r['status']} exit={r['exit_code']}" for r in results)+'\n',encoding='utf-8')
print('RC45_SOAK='+p['overall'])
PYSOAK
[ "$fail" -eq 0 ]
