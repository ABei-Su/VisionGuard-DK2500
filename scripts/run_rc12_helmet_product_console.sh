#!/usr/bin/env bash
set -euo pipefail

cd /home/su/桌面/visionguard

export VISIONGUARD_HELMET_CALIBRATION="configs/helmet_mount_calibration.json"
export VISIONGUARD_HELMET_MOUNTED="1"
export VISIONGUARD_LANG="${VISIONGUARD_LANG:-zh}"

echo "===== VisionGuard RC12 Helmet Product Console ====="
echo "calibration=${VISIONGUARD_HELMET_CALIBRATION}"
echo "entry=scripts/run_rc12_product_console.sh"
echo "intel_alerts=enabled software-only unless --arm-alerts"
echo "nano_arduino=independent_not_controlled_by_dk2500"
echo "lang=${VISIONGUARD_LANG}"

.venv/bin/python - <<'PY'
import json
from pathlib import Path

p = Path("configs/helmet_mount_calibration.json")
print("config_exists=", p.exists())
if p.exists():
    cfg = json.loads(p.read_text(encoding="utf-8"))
    cam = cfg.get("camera", {})
    print("front_main.verified_by_human=", cam.get("front_main", {}).get("verified_by_human"))
    print("rear_left.verified_by_human=", cam.get("rear_left", {}).get("verified_by_human"))
    print("rear_right.verified_by_human=", cam.get("rear_right", {}).get("verified_by_human"))
    print("rear_left.flip_horizontal=", cam.get("rear_left", {}).get("flip_horizontal"))
    print("h30.zero_calibrated=", cfg.get("h30", {}).get("zero_calibrated"))
    print("h30.yaw_display_only=", cfg.get("h30", {}).get("yaw_display_only"))
    print("lidar.mount_angle_offset_deg=", cfg.get("lidar", {}).get("mount_angle_offset_deg"))
    print("g60.indoor_no_fix_is_ok=", cfg.get("g60", {}).get("indoor_no_fix_is_ok"))
PY

extra_args=()
has_seconds=0
has_lang=0
for arg in "$@"; do
  if [[ "$arg" == "--seconds" || "$arg" == --seconds=* ]]; then
    has_seconds=1
  fi
  if [[ "$arg" == "--lang" || "$arg" == --lang=* ]]; then
    has_lang=1
  fi
done
if [[ "${has_seconds}" == "0" ]]; then
  extra_args+=(--seconds 0)
fi
if [[ "${has_lang}" == "0" ]]; then
  extra_args+=(--lang "${VISIONGUARD_LANG}")
fi

exec bash scripts/run_rc12_product_console.sh \
  --helmet-calibration "${VISIONGUARD_HELMET_CALIBRATION}" \
  "${extra_args[@]}" \
  "$@"
