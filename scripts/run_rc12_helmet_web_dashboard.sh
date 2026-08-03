#!/usr/bin/env bash
set -euo pipefail

cd /home/su/桌面/visionguard

export VISIONGUARD_HELMET_CALIBRATION="configs/helmet_mount_calibration.json"
export VISIONGUARD_HELMET_MOUNTED="1"
PORT="${PORT:-8016}"

echo "===== VisionGuard RC12 Helmet Web Dashboard ====="
echo "calibration=${VISIONGUARD_HELMET_CALIBRATION}"
echo "entry=scripts/run_rc12_web_dashboard.sh"
echo "web_remote_alert_arm=false"
echo "intel_alerts=status_display_only"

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

echo "Open:"
echo "http://127.0.0.1:${PORT}/"
echo "http://127.0.0.1:${PORT}/?lite=1"
echo "http://127.0.0.1:${PORT}/?fps=1"
echo "http://127.0.0.1:${PORT}/api/state"
echo "http://127.0.0.1:${PORT}/api/health"
echo "http://127.0.0.1:${PORT}/api/readiness"
echo "http://127.0.0.1:${PORT}/api/performance"

exec bash scripts/run_rc12_web_dashboard.sh \
  --helmet-calibration "${VISIONGUARD_HELMET_CALIBRATION}" \
  --port "${PORT}" \
  "$@"
