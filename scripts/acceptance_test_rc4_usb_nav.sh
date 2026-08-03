#!/usr/bin/env bash
set +e
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Run RC4 USB IMU/GPS acceptance checks and reports."
  echo "Usage: bash scripts/acceptance_test_rc4_usb_nav.sh"
  exit 0
fi
ROOT="/home/su/桌面/visionguard"
cd "$ROOT" || exit 1
mkdir -p reports data/demo_recordings
MD="reports/rc4_usb_nav_acceptance_report.md"
JSON="reports/rc4_usb_nav_acceptance_report.json"
LOG="reports/rc4_usb_nav_acceptance_output.log"
: > "$LOG"
run_step() {
  local name="$1"
  shift
  echo "===== $name =====" | tee -a "$LOG"
  "$@" >> "$LOG" 2>&1
  local code=$?
  echo "STEP_RESULT $name $code" | tee -a "$LOG"
  return $code
}
critical_fail=0
run_step compile python3 -m compileall -q src scripts tests; [ $? -eq 0 ] || critical_fail=$((critical_fail+1))
run_step generate_mock .venv/bin/python scripts/generate_mock_h30_g60_data.py; [ $? -eq 0 ] || critical_fail=$((critical_fail+1))
run_step usb_roles bash scripts/probe_usb_roles_rc4.sh; [ $? -eq 0 ] || critical_fail=$((critical_fail+1))
run_step h30_mock .venv/bin/python scripts/test_h30mini_usb_imu.py --mock --seconds 5; [ $? -eq 0 ] || critical_fail=$((critical_fail+1))
run_step g60_mock .venv/bin/python scripts/test_g60_usb_gps.py --mock --seconds 5; [ $? -eq 0 ] || critical_fail=$((critical_fail+1))
run_step rc4_mock_headless .venv/bin/python scripts/visionguard_final_console_rc4_usb_nav.py \
  --headless --seconds 10 --yolo-mode auto --yolo-cameras all --yolo-device NPU --auto-device \
  --class-profile riding --prefer-int8 --usb-imu-enable --usb-imu-mock --gps-enable --gps-mock --voice-probe
[ $? -eq 0 ] || critical_fail=$((critical_fail+1))
run_step h30_probe .venv/bin/python scripts/probe_h30mini_usb_imu.py --seconds 4; h30_code=$?
run_step g60_probe .venv/bin/python scripts/probe_g60_usb_gps.py --seconds 5; g60_code=$?
run_step rc4_real_headless .venv/bin/python scripts/visionguard_final_console_rc4_usb_nav.py \
  --headless --seconds 20 --yolo-mode auto --yolo-cameras all --yolo-device NPU --auto-device \
  --class-profile riding --prefer-int8 --usb-imu-enable --usb-imu-port auto --gps-enable --gps-port auto --voice-probe
[ $? -eq 0 ] || critical_fail=$((critical_fail+1))
run_step rc4_record_mock .venv/bin/python scripts/visionguard_final_console_rc4_usb_nav.py \
  --headless --seconds 10 --yolo-mode auto --yolo-cameras all --yolo-device NPU --auto-device \
  --class-profile riding --prefer-int8 --usb-imu-enable --usb-imu-mock --gps-enable --gps-mock --voice-probe \
  --record --record-path data/demo_recordings/test_rc4_usb_nav_mock.mp4 \
  --save-screenshot --screenshot-path data/demo_recordings/test_rc4_usb_nav_mock.jpg
[ $? -eq 0 ] || critical_fail=$((critical_fail+1))
python3 - "$JSON" "$MD" "$LOG" "$critical_fail" <<'PYJSON'
import json, re, sys
from pathlib import Path
json_path, md_path, log_path = map(Path, sys.argv[1:4])
critical_fail = int(sys.argv[4])
log = log_path.read_text(encoding='utf-8', errors='replace')
steps = []
for name, code in re.findall(r'STEP_RESULT\s+(\S+)\s+(\d+)', log):
    steps.append({'name': name, 'exit_code': int(code), 'status': 'PASS' if code == '0' else 'WARN_OR_FAIL'})
def read_result(path, key='result'):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8')).get(key, '')
    except Exception:
        return ''
h30 = read_result('reports/h30mini_usb_probe.json')
g60 = read_result('reports/g60_gps_probe.json')
if critical_fail:
    overall = 'FAIL_CORE_SYSTEM'
elif h30 in {'PASS'} and g60 in {'PASS_FIX'}:
    overall = 'PASS'
elif h30 != 'PASS' and g60 not in {'PASS_FIX', 'GPS_CONNECTED_NO_FIX'}:
    overall = 'PASS_WITH_NAV_LOST'
elif h30 != 'PASS':
    overall = 'PASS_WITH_IMU_LOST'
elif g60 == 'GPS_CONNECTED_NO_FIX':
    overall = 'PASS_WITH_GPS_NO_FIX'
else:
    overall = 'PASS_WITH_NAV_LOST'
payload = {
    'stage': 'RC4_USB_NAV',
    'overall': overall,
    'critical_failures': critical_fail,
    'h30_real_result': h30 or 'not_available',
    'g60_real_result': g60 or 'not_available',
    'steps': steps,
    'recording': 'data/demo_recordings/test_rc4_usb_nav_mock.mp4',
    'screenshot': 'data/demo_recordings/test_rc4_usb_nav_mock.jpg',
}
json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
lines = ['# RC4 USB Navigation Acceptance Report', '', f'Overall: **{overall}**', '', f'H30 real result: `{payload["h30_real_result"]}`', f'G60 real result: `{payload["g60_real_result"]}`', '', '## Step Results']
for step in steps:
    lines.append(f"- {step['name']}: {step['status']} (exit={step['exit_code']})")
lines += ['', '## Acceptance Logic', '- Three cameras, LiDAR, NPU INT8, main loop, and recording are core.', '- H30/G60 missing before hardware arrival is accepted as PASS_WITH_NAV_LOST.', '- GPS connected but no indoor fix is not a core failure.', '- Voice protocol UNKNOWN is expected in this stage.', '', 'Raw log: `reports/rc4_usb_nav_acceptance_output.log`.']
md_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
print('RC4_ACCEPTANCE=' + overall)
PYJSON
cat "$MD"
[ "$critical_fail" -eq 0 ]
