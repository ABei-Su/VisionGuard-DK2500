# H30 Orientation Validation

This note defines the validation boundary before H30 data can be used by the VisionGuard main fusion pipeline.

## Coordinate Frames

- H30 body coordinate frame: **FLU**
  - F: forward
  - L: left
  - U: up
- Geographic/navigation frame: **ENU**
  - E: east
  - N: north
  - U: up

## Current Parser State

- The H30 / Yesense YIS frame parser can decode `accel`, `gyro`, `euler_raw`, and `quaternion` from checksum-valid frames.
- `euler_raw` is intentionally named raw because the Euler order and mounting interpretation are not confirmed yet.
- Checksum-failed frames are debug-only and must not be used for orientation statistics, installation direction decisions, or fusion.

## Required Before Main Integration

Before H30 can be connected to any VisionGuard main program or risk fusion, confirm all of the following:

1. roll / pitch / yaw field order for the current H30 output mode
2. physical mounting direction on the helmet
3. axis remap from H30 FLU to the helmet body frame
4. ENU heading interpretation and yaw zero reference
5. magnetic calibration state
6. heading mode, including whether yaw is magnetic, fused, or relative
7. static sanity: acceleration norm near gravity while still
8. dynamic sanity: expected sign changes for controlled roll, pitch, and yaw movements

## Current Stage Rule

This stage is independent testing only.

- Do not connect H30 to the main VisionGuard console.
- Do not replace the old IMU path.
- Do not use `euler_raw` in risk fusion.
- Do not send configuration, flash/ROM save, or firmware update commands.
- Do not claim installation direction is validated until labeled orientation captures are reviewed.

## Suggested Captures

Run one capture per controlled pose:

```bash
.venv/bin/python scripts/h30_orientation_capture.py --label flat_still --frames 120 --settle-seconds 0.5
.venv/bin/python scripts/h30_orientation_capture.py --label nose_up --frames 120 --settle-seconds 0.5
.venv/bin/python scripts/h30_orientation_capture.py --label roll_left --frames 120 --settle-seconds 0.5
.venv/bin/python scripts/h30_orientation_capture.py --label yaw_left --frames 120 --settle-seconds 0.5
```

Compare the output means and ranges before deciding any axis remap or Euler field names.
