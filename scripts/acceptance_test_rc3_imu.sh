#!/usr/bin/env bash
set +e
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Run RC3 IMU Stage 4A acceptance checks and reports."
  echo "Usage: bash scripts/acceptance_test_rc3_imu.sh"
  exit 0
fi
ROOT="/home/su/桌面/visionguard"
cd "$ROOT" || exit 1
mkdir -p reports data/demo_recordings
MD="reports/rc3_imu_acceptance_report.md"
JSON="reports/rc3_imu_acceptance_report.json"
TMP="reports/rc3_imu_acceptance_output.log"
: > "$TMP"
run_step() {
  local name="$1"
  shift
  echo "===== $name =====" | tee -a "$TMP"
  "$@" >> "$TMP" 2>&1
  local code=$?
  echo "STEP_RESULT $name $code" | tee -a "$TMP"
  return $code
}
critical_fail=0
warnings=0
run_step compile python3 -m compileall -q src scripts tests; [ $? -eq 0 ] || critical_fail=$((critical_fail+1))
run_step usb_probe bash scripts/probe_usb_peripherals_stage4a.sh; [ $? -eq 0 ] || critical_fail=$((critical_fail+1))
run_step voice_probe .venv/bin/python scripts/test_voice_usb_probe.py; [ $? -eq 0 ] || warnings=$((warnings+1))
run_step imu_probe .venv/bin/python scripts/probe_esp32_imu_serial.py; [ $? -eq 0 ] || warnings=$((warnings+1))
run_step imu_test .venv/bin/python scripts/test_esp32_bno080_imu.py --port auto --seconds 5; [ $? -eq 0 ] || warnings=$((warnings+1))
run_step rc3_headless .venv/bin/python scripts/visionguard_final_console_rc3_imu.py \
  --headless --seconds 20 --yolo-mode auto --yolo-cameras all --yolo-device NPU \
  --auto-device --class-profile riding --prefer-int8 --imu-enable --imu-port auto --voice-probe
[ $? -eq 0 ] || critical_fail=$((critical_fail+1))
run_step rc3_record .venv/bin/python scripts/visionguard_final_console_rc3_imu.py \
  --headless --seconds 10 --yolo-mode auto --yolo-cameras all --yolo-device NPU \
  --auto-device --class-profile riding --prefer-int8 --imu-enable --imu-port auto --voice-probe \
  --record --record-path data/demo_recordings/test_rc3_imu_npu_int8.mp4 \
  --save-screenshot --screenshot-path data/demo_recordings/test_rc3_imu_npu_int8.jpg
[ $? -eq 0 ] || critical_fail=$((critical_fail+1))
if [ "$critical_fail" -eq 0 ]; then
  if grep -q 'ESP32_NOT_FOUND\|BNO080_NOT_FOUND\|PARTIAL' reports/esp32_bno080_imu_test.md 2>/dev/null; then
    overall="PASS_WITH_IMU_LOST"
  else
    overall="PASS"
  fi
else
  overall="FAIL"
fi
python3 - "$JSON" "$MD" "$TMP" "$overall" "$critical_fail" "$warnings" <<'PYJSON'
import json, sys, re
from pathlib import Path
json_path, md_path, tmp_path = map(Path, sys.argv[1:4])
overall = sys.argv[4]
critical_fail = int(sys.argv[5])
warnings = int(sys.argv[6])
log = tmp_path.read_text(encoding='utf-8', errors='replace')
steps = []
for name, code in re.findall(r'STEP_RESULT\s+(\S+)\s+(\d+)', log):
    step_status = 'PASS' if code == '0' else 'WARN_OR_FAIL'
    detail = ''
    if name == 'imu_test':
        try:
            result = json.loads(Path('reports/esp32_bno080_imu_test.json').read_text(encoding='utf-8')).get('result', '')
            detail = result
            if result.startswith('FAIL'):
                step_status = 'OPTIONAL_FAIL'
            elif result.startswith('PARTIAL'):
                step_status = 'OPTIONAL_PARTIAL'
        except Exception as exc:
            detail = f'unreadable: {exc}'
            step_status = 'OPTIONAL_UNKNOWN'
    if name == 'imu_probe':
        try:
            result = json.loads(Path('reports/imu_serial_probe.json').read_text(encoding='utf-8')).get('result', '')
            detail = result
            if result == 'ESP32_NOT_FOUND':
                step_status = 'OPTIONAL_FAIL'
        except Exception as exc:
            detail = f'unreadable: {exc}'
            step_status = 'OPTIONAL_UNKNOWN'
    steps.append({'name': name, 'exit_code': int(code), 'status': step_status, 'detail': detail})
payload = {
    'stage': '4A_RC3_IMU',
    'overall': overall,
    'critical_failures': critical_fail,
    'warnings': warnings,
    'steps': steps,
    'imu_optional': True,
    'voice_protocol_required': False,
    'recording': 'data/demo_recordings/test_rc3_imu_npu_int8.mp4',
    'screenshot': 'data/demo_recordings/test_rc3_imu_npu_int8.jpg',
}
json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
lines = ['# RC3 IMU Acceptance Report', '', f'Overall: **{overall}**', '', '## Step Results']
for step in steps:
    detail = f" result={step.get('detail')}" if step.get('detail') else ''
    lines.append(f"- {step['name']}: {step['status']} (exit={step['exit_code']}){detail}")
lines += ['', '## Acceptance Logic', '- Three cameras, LiDAR, NPU INT8, RC3 headless, and recording are critical.', '- ESP32-BNO080 IMU can be PASS, PARTIAL, or LOST without failing the main RC3 software demo.', '- Voice USB is probe-only in Stage 4A; protocol UNKNOWN does not fail acceptance.', '', '## Raw Log', 'See `reports/rc3_imu_acceptance_output.log`.']
md_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
PYJSON
echo "RC3_ACCEPTANCE=$overall"
echo "RC3_ACCEPTANCE_MD=$MD"
echo "RC3_ACCEPTANCE_JSON=$JSON"
[ "$critical_fail" -eq 0 ]
