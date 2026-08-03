#!/usr/bin/env bash
set +e
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Run full VisionGuard RC1 acceptance tests and write reports/rc1_acceptance_report.*"
  echo "Usage: bash scripts/acceptance_test_rc1.sh"
  exit 0
fi
ROOT="/home/su/桌面/visionguard"
cd "$ROOT" || exit 1
mkdir -p reports data/demo_recordings
RESULTS="reports/rc1_acceptance_steps.tsv"
MD="reports/rc1_acceptance_report.md"
JSON="reports/rc1_acceptance_report.json"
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

run_step compile python3 -m compileall -q src scripts tests
run_step probe_openvino .venv/bin/python scripts/probe_openvino_devices.py
run_step benchmark_cpu .venv/bin/python scripts/benchmark_openvino_devices.py --device CPU --iters 30
cp reports/benchmark_openvino_devices.json reports/benchmark_openvino_cpu.json 2>/dev/null
run_step benchmark_npu .venv/bin/python scripts/benchmark_openvino_devices.py --device NPU --iters 30
cp reports/benchmark_openvino_devices.json reports/benchmark_openvino_npu.json 2>/dev/null
run_step rc1_off .venv/bin/python scripts/visionguard_final_console_rc1.py --headless --seconds 10 --yolo-mode off
run_step rc1_mock .venv/bin/python scripts/visionguard_final_console_rc1.py --headless --seconds 10 --yolo-mode mock --yolo-cameras all
run_step rc1_npu .venv/bin/python scripts/visionguard_final_console_rc1.py --headless --seconds 20 --yolo-mode auto --yolo-cameras all --yolo-device NPU --auto-device
run_step record_mock .venv/bin/python scripts/visionguard_final_console_rc1.py --headless --seconds 10 --yolo-mode mock --yolo-cameras all --record --record-path data/demo_recordings/test_rc1_mock.mp4 --save-screenshot --screenshot-path data/demo_recordings/test_rc1_mock.jpg
run_step dataset_validation .venv/bin/python scripts/validate_dataset_v4.py --input dataset/raw_v4 --allow-empty
run_step pseudo_validation .venv/bin/python scripts/validate_pseudo_labels_v4.py --input dataset/pseudo_v4 --allow-empty
run_step recording_validation .venv/bin/python scripts/validate_recordings.py --input data/demo_recordings
run_step project_integrity .venv/bin/python scripts/check_project_integrity.py

python3 - "$RESULTS" "$JSON" "$MD" <<'PY'
import json, sys
from pathlib import Path
results_path, json_path, md_path = map(Path, sys.argv[1:])
steps = []
for line in results_path.read_text(encoding="utf-8").splitlines():
    name, status, rc = line.split("\t")
    steps.append({"name": name, "status": status, "returncode": int(rc)})
overall = "PASS" if all(step["status"] == "PASS" for step in steps) else "FAIL"
payload = {
    "status": overall,
    "steps": steps,
    "custom_model_trained": "NO",
    "coco_baseline_teacher": "YES",
    "pseudo_pipeline_ready": "YES",
    "no_label_evaluation_limitation_documented": "YES",
}
json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
lines = ["# RC1 Acceptance Report", "", f"Status: **{overall}**", "", "| Step | Status | Return code |", "| --- | --- | ---: |"]
for step in steps:
    lines.append(f"| {step['name']} | {step['status']} | {step['returncode']} |")
lines.extend(["", "Custom model trained: **NO**", "", "Current model: **COCO BASELINE TEACHER**", "", "Pseudo pipeline ready: **YES**", "", "No-label evaluation cannot provide precision/recall without ground truth."])
md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"ACCEPTANCE_RC1={overall}")
PY
status=$(python3 -c "import json; print(json.load(open('$JSON'))['status'])")
exit $([ "$status" = "PASS" ] && echo 0 || echo 1)

