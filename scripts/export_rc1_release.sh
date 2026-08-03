#!/usr/bin/env bash
set -euo pipefail
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Collect RC1 metrics, generate reports, and export a release tarball."
  echo "Usage: bash scripts/export_rc1_release.sh"
  exit 0
fi
ROOT="/home/su/桌面/visionguard"
cd "$ROOT"
mkdir -p reports
.venv/bin/python scripts/collect_rc1_metrics.py
.venv/bin/python scripts/generate_rc1_report.py
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="/home/su/桌面/visionguard_rc1_release_${STAMP}.tar.gz"
LIST="/home/su/桌面/visionguard_rc1_files_to_export.txt"
tar \
  --exclude='./.venv' \
  --exclude='./__pycache__' \
  --exclude='*/__pycache__' \
  --exclude='./snapshots' \
  --exclude='./dataset/raw' \
  --exclude='./dataset/raw_v4' \
  --exclude='./dataset/pseudo_v4/*/preview' \
  -czf "$OUT" \
  README.md configs docs scripts src reports data/demo_recordings models/yolov8n_openvino_model 2>/tmp/visionguard_rc1_tar_warnings.log
tar -tzf "$OUT" > "$LIST"
echo "RC1_RELEASE_PACKAGE=$OUT"
echo "RC1_FILE_LIST=$LIST"
