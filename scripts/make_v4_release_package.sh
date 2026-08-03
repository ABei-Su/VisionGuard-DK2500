#!/usr/bin/env bash
set -euo pipefail

cd /home/su/桌面/visionguard

STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="/home/su/桌面/visionguard_final_v4_release_${STAMP}.tar.gz"

tar \
  --exclude='.venv' \
  --exclude='**/__pycache__' \
  --exclude='snapshots' \
  --exclude='dataset/raw' \
  --exclude='dataset/raw_v4' \
  --exclude='dataset/pseudo_v4' \
  --exclude='dataset/pseudo_v4_filtered' \
  -czf "$OUT" .

echo "V4_RELEASE_PACKAGE=$OUT"

