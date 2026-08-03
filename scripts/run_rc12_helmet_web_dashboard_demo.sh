#!/usr/bin/env bash
set -euo pipefail
cd /home/su/桌面/visionguard
export VISIONGUARD_DEMO_OVERRIDE=1
export VISIONGUARD_HELMET_MOUNTED=1
export VISIONGUARD_HELMET_CALIBRATION="configs/helmet_mount_calibration.json"
echo "===== VisionGuard RC12 Helmet Demo Override ====="
echo "VISIONGUARD_DEMO_OVERRIDE=${VISIONGUARD_DEMO_OVERRIDE}"
echo "calibration=${VISIONGUARD_HELMET_CALIBRATION}"
echo "Demo URL: http://127.0.0.1:8016/?demo=1"
echo "Demo LAN URL: http://192.168.137.2:8016/?demo=1"
./scripts/run_rc12_helmet_web_dashboard.sh "$@"
