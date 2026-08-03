#!/usr/bin/env bash
set -u
cd /home/su/桌面/visionguard
mkdir -p logs/rc9 reports/rc9 recordings/rc9 datasets/visionguard configs

status="PASS"

run_step() {
  name="$1"
  shift
  echo "RC9_STEP_START name=$name"
  "$@"
  code=$?
  if [ "$code" -ne 0 ]; then
    echo "RC9_STEP_WARN name=$name code=$code"
    if [ "$status" = "PASS" ]; then status="WARN"; fi
  else
    echo "RC9_STEP_PASS name=$name"
  fi
}

run_step compile .venv/bin/python -m compileall \
  src/visionguard/calibration \
  src/visionguard/dataset \
  src/visionguard/voice \
  src/visionguard/reporting \
  src/visionguard/runtime \
  scripts/visionguard_rc9_calibration_assistant.py \
  scripts/visionguard_rc9_dataset_capture.py \
  scripts/visionguard_rc9_pseudo_label_review.py \
  scripts/visionguard_rc9_export_yolo_dataset.py \
  scripts/visionguard_rc9_stability_test.py \
  scripts/visionguard_rc9_health_watchdog.py \
  scripts/visionguard_rc9_voice_probe.py \
  scripts/visionguard_rc9_generate_status_report.py

LATEST_CSV=$(ls -t recordings/rc8/*.csv recordings/rc7/*.csv recordings/rc6/*.csv 2>/dev/null | head -n 1)
if [ -n "${LATEST_CSV:-}" ]; then
  run_step rc8_replay .venv/bin/python scripts/visionguard_rc8_live_console.py --mode replay --replay-csv "$LATEST_CSV" --headless --seconds 3 --save-screenshots-dir reports/rc9/rc8_replay_quick --screenshot-every-sec 1
else
  echo "RC9_STEP_WARN name=rc8_replay reason=no_csv"
  status="WARN"
fi

run_step rc8_live_yolo_off .venv/bin/python scripts/visionguard_rc8_live_console.py --mode live --headless --seconds 20 --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode off
run_step rc8_live_yolo_real .venv/bin/python scripts/visionguard_rc8_live_console.py --mode live --headless --seconds 20 --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --yolo-device AUTO --prefer-int8
run_step calibration .venv/bin/python scripts/visionguard_rc9_calibration_assistant.py --headless --dry-run --samples 60 --seconds 5
run_step dataset_yolo_off .venv/bin/python scripts/visionguard_rc9_dataset_capture.py --headless --seconds 10 --fps 5 --save-every-n 2 --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode off --session-name rc9_demo_yolo_off_check
run_step dataset_yolo_real .venv/bin/python scripts/visionguard_rc9_dataset_capture.py --headless --seconds 10 --fps 5 --save-every-n 2 --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --enable-yolo --yolo-mode real --yolo-device AUTO --prefer-int8 --session-name rc9_demo_yolo_real_check

LATEST_SESSION=$(ls -td datasets/visionguard/sessions/* 2>/dev/null | head -n 1)
if [ -n "${LATEST_SESSION:-}" ]; then
  run_step pseudo_review .venv/bin/python scripts/visionguard_rc9_pseudo_label_review.py --session "$LATEST_SESSION" --min-conf 0.25
  run_step yolo_export .venv/bin/python scripts/visionguard_rc9_export_yolo_dataset.py --session "$LATEST_SESSION" --allow-pseudo --val-ratio 0.2
else
  echo "RC9_STEP_WARN name=dataset_tools reason=no_latest_session"
  status="WARN"
fi

run_step stability .venv/bin/python scripts/visionguard_rc9_stability_test.py --seconds 60 --headless --enable-cameras --enable-lidar --enable-h30-ui --enable-g60-ui --yolo-mode real --profile-latency
run_step health_watchdog .venv/bin/python scripts/visionguard_rc9_health_watchdog.py --seconds 30 --interval 2 --json-out reports/rc9/health_watchdog_30s.json
run_step voice_probe .venv/bin/python scripts/visionguard_rc9_voice_probe.py --seconds 5 --read-only
run_step status_report .venv/bin/python scripts/visionguard_rc9_generate_status_report.py --out-md reports/rc9/visionguard_rc9_status_report.md --out-json reports/rc9/visionguard_rc9_status_report.json

if [ "$status" = "PASS" ]; then
  echo "RC9_INDOOR_COMPLETE_PASS"
elif [ "$status" = "WARN" ]; then
  echo "RC9_INDOOR_COMPLETE_WARN"
else
  echo "RC9_INDOOR_COMPLETE_FAIL"
fi
