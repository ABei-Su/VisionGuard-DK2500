#!/usr/bin/env bash
set +e
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Run VisionGuard RC1 read-only health checks and write reports/health_check_rc1.*"
  echo "Usage: bash scripts/health_check_rc1.sh"
  exit 0
fi
ROOT="/home/su/桌面/visionguard"
cd "$ROOT" || exit 1
mkdir -p reports
MD="reports/health_check_rc1.md"
JSON="reports/health_check_rc1.json"
LOG="reports/health_check_rc1.log"
: > "$LOG"
pass=0
fail=0
warn=0
rows=()

record() {
  local name="$1"
  local status="$2"
  local detail="$3"
  rows+=("$name|$status|$detail")
  if [ "$status" = "PASS" ]; then pass=$((pass + 1)); elif [ "$status" = "WARN" ]; then warn=$((warn + 1)); else fail=$((fail + 1)); fi
  printf '%s: %s %s\n' "$name" "$status" "$detail" | tee -a "$LOG"
}

run_step() {
  local name="$1"
  shift
  "$@" >> "$LOG" 2>&1
  local rc=$?
  if [ $rc -eq 0 ]; then record "$name" "PASS" "rc=0"; else record "$name" "FAIL" "rc=$rc"; fi
}

[ "$PWD" = "$ROOT" ] && record "project_path" "PASS" "$PWD" || record "project_path" "FAIL" "$PWD"
[ -x ".venv/bin/python" ] && record "venv_python" "PASS" ".venv/bin/python" || record "venv_python" "FAIL" "missing"
.venv/bin/python -c "import openvino" >> "$LOG" 2>&1
[ $? -eq 0 ] && record "openvino_import" "PASS" "import ok" || record "openvino_import" "FAIL" "import failed"
devices=$(.venv/bin/python -c "from openvino import Core; print(','.join(Core().available_devices))" 2>> "$LOG")
echo "available_devices=$devices" >> "$LOG"
echo "$devices" | grep -qw "NPU" && record "openvino_npu_visible" "PASS" "$devices" || record "openvino_npu_visible" "FAIL" "$devices"
[ -s "models/yolov8n_openvino_model/yolov8n.xml" ] && record "model_xml" "PASS" "exists" || record "model_xml" "FAIL" "missing"
for dev in /dev/video0 /dev/video2 /dev/video4 /dev/ttyUSB0; do
  [ -e "$dev" ] && record "node_$dev" "PASS" "exists" || record "node_$dev" "FAIL" "missing"
done
for grp in dialout video render; do
  groups | grep -qw "$grp" && record "group_$grp" "PASS" "user in group" || record "group_$grp" "WARN" "user not in group"
done
for pkg in intel-driver-compiler-npu intel-fw-npu intel-level-zero-npu libze1; do
  dpkg-query -W -f='${Status}' "$pkg" >/dev/null 2>&1
  [ $? -eq 0 ] && record "pkg_$pkg" "PASS" "installed" || record "pkg_$pkg" "WARN" "not confirmed"
done
[ -e "/dev/accel/accel0" ] && record "node_/dev/accel/accel0" "PASS" "exists" || record "node_/dev/accel/accel0" "WARN" "missing"
run_step "rc1_headless_5s_off" .venv/bin/python scripts/visionguard_final_console_rc1.py --headless --seconds 5 --yolo-mode off

status="PASS"
[ $fail -gt 0 ] && status="FAIL"
{
  echo "# RC1 Health Check"
  echo
  echo "Status: **$status**"
  echo
  echo "| Check | Status | Detail |"
  echo "| --- | --- | --- |"
  for row in "${rows[@]}"; do
    IFS='|' read -r name st detail <<< "$row"
    echo "| $name | $st | $detail |"
  done
} > "$MD"

python3 - "$JSON" "$status" "$pass" "$warn" "$fail" "${rows[@]}" <<'PY'
import json, sys
path, status, passed, warned, failed, *rows = sys.argv[1:]
items = []
for row in rows:
    name, st, detail = row.split("|", 2)
    items.append({"name": name, "status": st, "detail": detail})
with open(path, "w", encoding="utf-8") as fh:
    json.dump({"status": status, "pass": int(passed), "warn": int(warned), "fail": int(failed), "checks": items}, fh, indent=2)
PY

echo "HEALTH_CHECK_RC1=$status"
exit $([ "$status" = "PASS" ] && echo 0 || echo 1)

