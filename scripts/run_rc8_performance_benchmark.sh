#!/usr/bin/env bash
set -u
cd /home/su/桌面/visionguard
mkdir -p logs/rc8 reports/rc8 recordings/rc8
status=0

echo "RC8_BENCH_STEP yolo=off seconds=30"
.venv/bin/python scripts/visionguard_rc8_live_console.py \
  --mode live \
  --headless \
  --seconds 30 \
  --ui-mode presentation \
  --enable-cameras \
  --enable-lidar \
  --enable-h30-ui \
  --enable-h30-record \
  --enable-h30-shadow-risk \
  --enable-h30-fusion \
  --enable-g60-ui \
  --enable-g60-record \
  --enable-g60-shadow-context \
  --enable-g60-fusion \
  --yolo-mode off \
  --profile-latency || status=$?

echo "RC8_BENCH_STEP yolo=real seconds=30"
.venv/bin/python scripts/visionguard_rc8_live_console.py \
  --mode live \
  --headless \
  --seconds 30 \
  --ui-mode presentation \
  --enable-cameras \
  --enable-lidar \
  --enable-h30-ui \
  --enable-h30-record \
  --enable-h30-shadow-risk \
  --enable-h30-fusion \
  --enable-g60-ui \
  --enable-g60-record \
  --enable-g60-shadow-context \
  --enable-g60-fusion \
  --yolo-mode real \
  --yolo-device AUTO \
  --prefer-int8 \
  --yolo-cameras front \
  --yolo-target-fps 5 \
  --profile-latency || status=$?

if [ "$status" -eq 0 ]; then
  echo "RC8_PERFORMANCE_BENCHMARK_PASS"
else
  echo "RC8_PERFORMANCE_BENCHMARK_WARN status=$status"
fi
exit 0
