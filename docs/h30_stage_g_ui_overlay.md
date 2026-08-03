# H30 Stage G UI Overlay

Stage G adds H30 pose as an optional UI overlay. It is off by default and remains display-only.

## Enable Flag

H30 UI overlay is enabled only with:

```bash
--enable-h30-ui
```

When this flag is not set, the wrapper does not open the H30 serial port.

## Displayed Fields

The overlay/log output shows:

- `H30 OK`, `H30 INVALID`, or `H30 UNAVAILABLE`
- `pitch_deg`
- `roll_deg`
- `yaw_deg`
- valid flag or valid rate
- `accel_norm`
- `quat_norm`
- `DISPLAY ONLY`
- `FUSION OFF`
- `ALERT OFF`

Suggested display text:

```text
H30 OK pitch=+2.9 roll=-0.9 yaw=-42.3
valid=99.9% accel=9.78 quat=1.000
DISPLAY ONLY | FUSION OFF | ALERT OFF
```

## Safety Boundary

H30 pose is not sent to risk fusion, TTC, alert logic, YOLO, NPU, LiDAR, or camera code. H30 does not affect `risk_score` and cannot trigger warnings or alerts.

Yaw is shown only as wrapped raw display output. It is not yet confirmed as a magnetically calibrated safety heading.

## Failure Behavior

If H30 is missing, invalid, or unreadable, the UI continues running and displays `H30 UNAVAILABLE` or `H30 INVALID`.

## Future Stage

If H30 should ever affect risk fusion, that must be designed as a separate Stage H. The Stage G overlay must not be reused directly as a safety decision input.
