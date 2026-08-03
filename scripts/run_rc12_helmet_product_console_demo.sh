#!/usr/bin/env bash
set -euo pipefail
cd /home/su/桌面/visionguard
export VISIONGUARD_DEMO_OVERRIDE=1
export VISIONGUARD_HELMET_MOUNTED=1
export VISIONGUARD_HELMET_CALIBRATION="configs/helmet_mount_calibration.json"
echo "===== VisionGuard RC12 Helmet Demo Override ====="
echo "VISIONGUARD_DEMO_OVERRIDE=${VISIONGUARD_DEMO_OVERRIDE}"
echo "calibration=${VISIONGUARD_HELMET_CALIBRATION}"
./scripts/run_rc12_helmet_product_console.sh --lang zh "$@"
