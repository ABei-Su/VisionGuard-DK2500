# RC6.2 Indoor Engineering Pack

RC6.2 adds engineering tools for indoor checks, recording analysis, and offline replay. It does not change RC6 fusion algorithms, sensor drivers, LiDAR thresholds, YOLO/NPU/model loading, TTC, or alert logic.

## Tools

- `scripts/visionguard_rc6_health_check.py`: checks cameras, LiDAR, H30, G60, imports, and optional YOLO/OpenVINO availability.
- `scripts/analyze_rc6_recording.py`: summarizes `recordings/rc6/*.csv` without hardware.
- `scripts/replay_rc6_recording.py`: replays RC6 CSV files in headless or simple visual mode without hardware.
- `scripts/run_rc6_indoor_diagnostics.sh`: runs health check, analyzes the latest CSV, and replays it headless.

## Health Status

- `RC6_HEALTH_PASS`: core checks are OK and there are no warnings.
- `RC6_HEALTH_WARN`: devices are readable, but expected indoor warnings exist, such as G60 no-fix or LiDAR close returns.
- `RC6_HEALTH_FAIL`: a required device cannot be opened/read, or H30 valid rate is below the threshold.

G60 indoor no-fix is WARN/INFO, not failure. A G60 fix generally requires outdoor sky visibility and time to acquire satellites.

LiDAR packets/points being normal means the LiDAR health path is OK. Indoor DANGER can still be caused by nearby walls, desks, cables, hands, mounts, or other close returns. RC6.2 does not add self-mask logic and does not modify thresholds.

## Analyze and Replay

The analyze tool is intended for post-run CSV review after lab or field sessions. It reports H30 pose ranges, G60 fix status, LiDAR distance ranges, and risk source counts.

The replay tool does not open cameras or serial ports. It is useful for UI/report testing only and must not be treated as a real performance evaluation.

## Boundaries

- Current custom model trained = NO.
- Manual ground truth = NO.
- mAP / precision / recall are not verified.
- G60 no-fix does not participate in risk.
- H30 yaw is display only.
- G60 course is display only.
- H30/G60 alerts default to off.
