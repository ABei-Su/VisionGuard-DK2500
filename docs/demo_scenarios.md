# VisionGuard Demo Scenarios

All scenarios run without new hardware and can export CSV for debugging.

## safe_cruise

Purpose: confirm low-risk baseline. LiDAR distances remain mostly 4-8 m, YOLO has no close target, alert stays off.

## front_person_close

Purpose: validate YOLO + LiDAR front fusion. A person is detected while front LiDAR distance approaches notice, warning, and danger thresholds.

## rear_left_vehicle_approaching

Purpose: validate rear-left blind-zone awareness and left-side vibration policy. LiDAR rear-left sector approaches over time.

## rear_right_bicycle_approaching

Purpose: validate rear-right blind-zone awareness and right-side vibration policy.

## sudden_front_obstacle

Purpose: validate fast DANGER transition for a sudden close front obstacle.

## head_turn_left_blindspot

Purpose: validate IMU yaw/head-turn fusion with a left/rear-left obstacle.

## voice_stop_command

Purpose: validate voice command risk escalation and alert behavior.

## noisy_lidar

Purpose: validate invalid/noisy point filtering and stable fusion behavior.

## Useful Commands

```bash
python scripts/run_scenario_replay.py --scenario front_person_close --duration 10 --no-hud --output-csv data/front_person_close.csv
python scripts/export_demo_scenarios.py
```
