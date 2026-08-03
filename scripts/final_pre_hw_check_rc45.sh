#!/usr/bin/env bash
set +e
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Run the full RC4.5 pre-hardware final check."
  echo "Usage: bash scripts/final_pre_hw_check_rc45.sh"
  exit 0
fi
ROOT="/home/su/桌面/visionguard"
cd "$ROOT" || exit 1
mkdir -p reports
LOG="reports/rc45_final_pre_hw_check_output.log"
JSON="reports/rc45_final_pre_hw_check.json"
MD="reports/rc45_final_pre_hw_check.md"
: > "$LOG"
run_step() {
  local name="$1"; shift
  echo "===== $name =====" | tee -a "$LOG"
  "$@" >> "$LOG" 2>&1
  local code=$?
  echo "FINAL_STEP $name $code" | tee -a "$LOG"
  return $code
}
fail=0
warn=0
run_step compile python3 -m compileall -q src scripts tests || fail=$((fail+1))
run_step audit .venv/bin/python scripts/audit_visionguard_pre_hw.py || warn=$((warn+1))
run_step config .venv/bin/python scripts/validate_configs_rc45.py || fail=$((fail+1))
run_step parsers .venv/bin/python scripts/validate_parsers_rc45.py || fail=$((fail+1))
run_step usb_roles bash scripts/probe_usb_roles_rc4.sh || warn=$((warn+1))
run_step h30_mock .venv/bin/python scripts/test_h30mini_usb_imu.py --mock --seconds 5 || fail=$((fail+1))
run_step g60_mock .venv/bin/python scripts/test_g60_usb_gps.py --mock --seconds 5 || fail=$((fail+1))
run_step rc45_mock .venv/bin/python scripts/visionguard_final_console_rc45_polished.py --headless --seconds 10 --yolo-mode auto --yolo-cameras all --yolo-device NPU --auto-device --class-profile riding --prefer-int8 --usb-imu-enable --usb-imu-mock --gps-enable --gps-mock --voice-probe || fail=$((fail+1))
run_step rc45_real_fallback .venv/bin/python scripts/visionguard_final_console_rc45_polished.py --headless --seconds 10 --yolo-mode auto --yolo-cameras all --yolo-device NPU --auto-device --class-profile riding --prefer-int8 --usb-imu-enable --usb-imu-port auto --gps-enable --gps-port auto --voice-probe || fail=$((fail+1))
run_step profile .venv/bin/python scripts/profile_rc45_runtime.py || fail=$((fail+1))
run_step soak bash scripts/soak_test_rc45_headless.sh || fail=$((fail+1))
run_step docs .venv/bin/python scripts/check_docs_claims_rc45.py || warn=$((warn+1))
python3 - "$JSON" "$MD" "$LOG" "$fail" "$warn" <<'PYFINAL'
import json,re,sys
from pathlib import Path
jp,mp,lp=map(Path,sys.argv[1:4]); fail=int(sys.argv[4]); warn=int(sys.argv[5]); log=lp.read_text(encoding='utf-8',errors='replace')
steps=[{'name':n,'exit_code':int(c),'status':'PASS' if c=='0' else 'FAIL_OR_WARN'} for n,c in re.findall(r'FINAL_STEP\s+(\S+)\s+(\d+)',log)]
if fail:
    overall='FAIL'
elif warn:
    overall='PASS_WITH_WARNINGS'
else:
    # Hardware is expected pending if H30/G60 probes are not real-verified.
    overall='PASS_WITH_NAV_HARDWARE_PENDING'
p={'overall':overall,'failures':fail,'warnings':warn,'steps':steps,'allowed_warnings':['H30 real not found','G60 real not found','GPS no fix','Voice protocol unknown','Custom model not trained','No ground truth metrics']}
jp.write_text(json.dumps(p,indent=2,ensure_ascii=False),encoding='utf-8')
lines=['# RC4.5 Final Pre-Hardware Check','',f'Overall: **{overall}**','',f'Failures: {fail}',f'Warnings: {warn}','','## Steps']
for s in steps: lines.append(f"- {s['name']}: {s['status']} exit={s['exit_code']}")
lines += ['','## Notes','- H30 MINI and G60 GPS are expected to be pending until hardware arrives.','- Voice USB protocol UNKNOWN is accepted.','- Custom YOLO model is NOT TRAINED.','- Ground-truth mAP/precision/recall is NOT available.']
mp.write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('RC45_FINAL_CHECK='+overall)
PYFINAL
[ "$fail" -eq 0 ]
