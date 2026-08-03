# VisionGuard Code Quality Notes

## Checked Areas

- Configuration consistency for three cameras, YOLO REAL, mock-only pending hardware, and legacy optional modules.
- LiDAR mock and sector summary filtering for invalid, NaN, infinite, and over-range points.
- Spatial awareness handling of missing LiDAR/IMU/voice data.
- Alert policy behavior when GPIO pins or GPIO library are unavailable.
- Scenario replay no-hardware operation and CSV export.
- Status/check scripts behavior when `/dev/video*`, `/dev/ttyUSB*`, or real I2C targets are not visible.

## Fixed In This Pass

- Added LiDAR `nearest_zone`, invalid point count, coverage ratio, angle offset handling, and sector smoothing.
- Added risk score, raw/stable risk, hysteresis, primary threat zone/type, and recommended action.
- Expanded alert command fields and made buzzer use more conservative.
- Added `voice quiet` behavior: suppresses buzzer only, not visual or vibration risk.
- Added `--scan-all` and `--target` to I2C checks.
- Added scenario CSV columns for risk score, nearest zone, alert pattern, recommended action, and reasons.

## Remaining TODO

- Real T-MINI PLUS UART protocol parser is still pending vendor frame documentation.
- Real GPIO/PWM alert output must remain dry-run until MOSFET/driver wiring is validated.
- Risk thresholds need real riding data before final tuning.
- LiDAR angle offset must be calibrated after physical mounting.
- Camera device visibility depends on the actual terminal/container environment; scripts warn rather than fail when nodes are hidden.
