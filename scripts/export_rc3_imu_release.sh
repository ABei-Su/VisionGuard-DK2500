#!/usr/bin/env bash
set -euo pipefail
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Export RC3 IMU release archive to /home/su/visionguard_exports."
  echo "Usage: bash scripts/export_rc3_imu_release.sh"
  exit 0
fi
ROOT="/home/su/桌面/visionguard"
EXPORT_DIR="/home/su/visionguard_exports"
cd "$ROOT"
mkdir -p "$EXPORT_DIR" reports
STAMP="$(date +%Y%m%d_%H%M%S)"
ARCHIVE="$EXPORT_DIR/visionguard_rc3_imu_release_${STAMP}.tar.gz"
LIST="$EXPORT_DIR/visionguard_rc3_imu_files_to_export.txt"
find docs configs scripts src firmware reports data/demo_recordings models/yolov8n_openvino_model models/yolov8n_openvino_int8_rc2 \
  -type f 2>/dev/null | sort > "$LIST"
tar \
  --exclude='./.venv' \
  --exclude='./__pycache__' \
  --exclude='./snapshots' \
  --exclude='./dataset/raw' \
  --exclude='./dataset/raw_v4' \
  --exclude='./dataset/pseudo_v4' \
  --exclude='./dataset/pseudo_v4_filtered' \
  --exclude='./dataset/yolo_pseudo_v4' \
  --exclude='./dataset/calibration_v4' \
  -czf "$ARCHIVE" \
  docs configs scripts src firmware reports data/demo_recordings models/yolov8n_openvino_model models/yolov8n_openvino_int8_rc2
printf 'RC3_RELEASE_ARCHIVE=%s\n' "$ARCHIVE"
printf 'RC3_RELEASE_FILE_LIST=%s\n' "$LIST"
