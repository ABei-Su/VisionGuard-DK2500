#!/usr/bin/env bash
set +e
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Run RC2 INT8 acceptance: setup NNCF, quantize, benchmark, run, record, validate."
  echo "Usage: bash scripts/acceptance_test_rc2_int8.sh"
  exit 0
fi
ROOT="/home/su/桌面/visionguard"
cd "$ROOT" || exit 1
mkdir -p reports data/demo_recordings
RESULTS="reports/rc2_int8_acceptance_steps.tsv"
MD="reports/rc2_int8_acceptance_report.md"
JSON="reports/rc2_int8_acceptance_report.json"
: > "$RESULTS"

run_step() {
  local name="$1"
  shift
  echo "== $name =="
  "$@"
  local rc=$?
  local status="PASS"
  [ $rc -ne 0 ] && status="FAIL"
  printf '%s\t%s\t%s\n' "$name" "$status" "$rc" >> "$RESULTS"
  echo "$name $status rc=$rc"
  return 0
}

run_step compileall python3 -m compileall -q src scripts tests
run_step setup_nncf bash scripts/setup_nncf_env.sh
run_step quantize .venv/bin/python scripts/quantize_yolov8n_openvino_int8.py --model models/yolov8n_openvino_model/yolov8n.xml --calibration-dir dataset/calibration_v4 --output models/yolov8n_openvino_int8_rc2 --subset-size 300 --target-device NPU --overwrite
run_step benchmark .venv/bin/python scripts/benchmark_fp_vs_int8.py --device all --iters 50
run_step rc2_headless .venv/bin/python scripts/visionguard_final_console_rc2_int8.py --headless --seconds 10 --yolo-mode auto --yolo-cameras all --yolo-device NPU --auto-device --class-profile riding --prefer-int8
run_step rc2_record .venv/bin/python scripts/visionguard_final_console_rc2_int8.py --headless --seconds 10 --yolo-mode auto --yolo-cameras all --yolo-device NPU --auto-device --class-profile riding --prefer-int8 --record --record-path data/demo_recordings/test_rc2_int8_npu.mp4 --save-screenshot --screenshot-path data/demo_recordings/test_rc2_int8_npu.jpg
run_step recording_validation .venv/bin/python scripts/validate_recordings.py --input data/demo_recordings

python3 - "$RESULTS" "$JSON" "$MD" <<'PY'
import json, sys
from pathlib import Path
steps_path, json_path, md_path = map(Path, sys.argv[1:])
steps = []
for line in steps_path.read_text(encoding="utf-8").splitlines():
    name, status, rc = line.split("\t")
    steps.append({"name": name, "status": status, "returncode": int(rc)})
overall = "PASS" if all(step["status"] == "PASS" for step in steps) else "FAIL"
payload = {
    "status": overall,
    "steps": steps,
    "custom_model_trained": "NO",
    "manual_ground_truth": "NO",
    "int8_target": "COCO baseline OpenVINO IR",
}
json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
lines = ["# RC2 INT8 Acceptance Report", "", f"Status: **{overall}**", "", "| Step | Status | Return code |", "| --- | --- | ---: |"]
for step in steps:
    lines.append(f"| {step['name']} | {step['status']} | {step['returncode']} |")
lines.extend(["", "Custom model trained: **NO**", "", "Manual ground truth: **NO**", "", "INT8 target: **COCO baseline OpenVINO IR**"])
md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"RC2_INT8_ACCEPTANCE={overall}")
PY
status=$(python3 -c "import json; print(json.load(open('$JSON'))['status'])")
exit $([ "$status" = "PASS" ] && echo 0 || echo 1)

