#!/usr/bin/env bash
set -euo pipefail
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Export VisionGuard RC2 INT8 release tarball."
  echo "Usage: bash scripts/export_rc2_int8_release.sh"
  exit 0
fi
ROOT="/home/su/桌面/visionguard"
cd "$ROOT"
mkdir -p reports
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="/home/su/桌面/visionguard_rc2_int8_release_${STAMP}.tar.gz"
LIST="/home/su/桌面/visionguard_rc2_int8_files_to_export.txt"
tar \
  --exclude='./.venv' \
  --exclude='./__pycache__' \
  --exclude='*/__pycache__' \
  --exclude='./snapshots' \
  --exclude='./dataset/raw' \
  --exclude='./dataset/raw_v4' \
  --exclude='./dataset/pseudo_v4/*/preview' \
  -czf "$OUT" \
  README.md configs docs scripts src reports data/demo_recordings models/yolov8n_openvino_model models/yolov8n_openvino_int8_rc2 2>/tmp/visionguard_rc2_int8_tar_warnings.log
tar -tzf "$OUT" > "$LIST"
echo "RC2_INT8_RELEASE_PACKAGE=$OUT"
echo "RC2_INT8_FILE_LIST=$LIST"
