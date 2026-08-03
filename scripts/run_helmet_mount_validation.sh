#!/usr/bin/env bash
set -euo pipefail

cd /home/su/桌面/visionguard

mkdir -p logs/helmet_mount reports/helmet_mount

echo "===== VisionGuard Helmet Mount Validation ====="

echo "===== 1. Preflight ====="
.venv/bin/python scripts/visionguard_helmet_mount_preflight.py || true

echo "===== 2. Camera orientation check ====="
.venv/bin/python scripts/visionguard_helmet_camera_orientation_check.py --seconds 5 || true

echo "===== 3. H30 status / zero suggestion ====="
.venv/bin/python scripts/visionguard_helmet_h30_zero_calibrate.py --seconds 10 || true

echo "===== 4. LiDAR mount check ====="
.venv/bin/python scripts/visionguard_helmet_lidar_mount_check.py --seconds 15 || true

echo "===== 5. G60 status check ====="
.venv/bin/python scripts/visionguard_helmet_g60_status_check.py --seconds 20 || true

echo "===== 6. RC12 helmet mounted smoke ====="
.venv/bin/python scripts/visionguard_rc12_helmet_mounted_smoke.py --seconds 60 || true

echo "===== 7. Build combined report ====="
.venv/bin/python scripts/visionguard_helmet_mount_report_builder.py || true

echo "===== Done. See reports/helmet_mount ====="
