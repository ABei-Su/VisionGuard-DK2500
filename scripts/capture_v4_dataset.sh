#!/usr/bin/env bash
set -euo pipefail

cd /home/su/桌面/visionguard

SCENE="indoor_lab"
SECONDS="60"
FPS_SAVE="2"
SESSION_NAME=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --scene) SCENE="$2"; shift 2 ;;
    --seconds) SECONDS="$2"; shift 2 ;;
    --fps-save) FPS_SAVE="$2"; shift 2 ;;
    --session-name) SESSION_NAME="$2"; shift 2 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$SESSION_NAME" ]]; then
  SESSION_NAME="v4_${SCENE}_$(date +%Y%m%d_%H%M%S)"
fi

.venv/bin/python scripts/capture_visionguard_dataset.py \
  --seconds "$SECONDS" \
  --fps-save "$FPS_SAVE" \
  --scene "$SCENE" \
  --session-name "$SESSION_NAME" \
  --headless

mkdir -p dataset/raw_v4
if [[ -d "dataset/raw/$SESSION_NAME" ]]; then
  rm -rf "dataset/raw_v4/$SESSION_NAME"
  cp -a "dataset/raw/$SESSION_NAME" "dataset/raw_v4/$SESSION_NAME"
fi

echo "V4_SESSION=dataset/raw_v4/$SESSION_NAME"
echo "front images=$(find "dataset/raw_v4/$SESSION_NAME/front" -name '*.jpg' 2>/dev/null | wc -l)"
echo "left images=$(find "dataset/raw_v4/$SESSION_NAME/left" -name '*.jpg' 2>/dev/null | wc -l)"
echo "right images=$(find "dataset/raw_v4/$SESSION_NAME/right" -name '*.jpg' 2>/dev/null | wc -l)"
echo "lidar json=$(find "dataset/raw_v4/$SESSION_NAME/lidar" -name '*.json' 2>/dev/null | wc -l)"

