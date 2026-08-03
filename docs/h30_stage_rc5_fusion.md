# H30 Stage RC5 Fusion Experiment

RC5 is a new experimental entry point. It does not replace RC1, RC2, or the existing YOLO HUD.

## Default Safety Boundary

By default H30 is disabled. If no H30 flag is provided, RC5 does not open the H30 serial port and does not change the existing LiDAR/YOLO risk result.

H30 capabilities are separately gated:

- `--enable-h30-ui` displays pitch/roll/yaw.
- `--enable-h30-record` records pose/risk samples.
- `--enable-h30-shadow-risk` computes H30 pose risk but does not alter final risk.
- `--enable-h30-fusion` explicitly allows pitch/roll pose risk to affect final risk.
- `--enable-h30-alerts` only marks H30 alerts as allowed; RC5 does not control physical alert hardware.

## Yaw Policy

Yaw is display-only and recording-only. It is not used for fusion because magnetic calibration and helmet mounting have not been validated.

## Fusion Policy

H30 fusion uses pitch and roll only. Initial engineering thresholds are:

- warn: 25 degrees
- danger: 45 degrees
- debounce: 0.5 seconds

The H30 pose score is conservative:

- OK: 0.0
- WARN: 0.35
- DANGER: 0.65

When `--enable-h30-fusion` is set, final risk is `max(base_risk_score, h30_pose_score)`. H30 unavailable or invalid samples do not raise or lower risk.

These thresholds are engineering defaults and are not validated by a labeled safety dataset.

## Current Model / Evaluation Boundary

- custom model trained = NO
- manual ground truth = NO
- mAP / precision / recall = NOT VERIFIED

The current YOLO baseline remains the existing project model. RC5 does not alter YOLO/NPU/model loading logic.

## Recommended Test Order

Before open-area testing, run record-only first:

1. Static still.
2. Head down.
3. Head up.
4. Left/right tilt.
5. Normal walking.
6. Helmet/riding simulation.

Only after reviewing recordings should shadow risk or fusion be enabled.

## LiDAR Note

In a cluttered lab, T-mini Plus may report near-distance DANGER from hands, cables, table edges, brackets, or device structure. RC5 does not add self-mask logic and does not modify existing LiDAR WARNING/DANGER thresholds.
