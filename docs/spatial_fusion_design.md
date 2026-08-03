# Spatial Fusion Design

## Inputs

Spatial awareness combines:

- YOLO detections from `front_main`
- T-MINI PLUS LiDAR scan or sector summary
- BNO080/BNO085 IMU yaw / pitch / roll
- Voice command state
- Legacy TOF and LD2410B data only when `legacy_fusion.enabled=true`

## Direction Zones

Angle convention:

- 0 deg = front
- 90 deg = left
- 180 deg = rear
- 270 deg = right

Current sector definitions:

- front: -30 deg to +30 deg
- front_left: 30 deg to 75 deg
- left: 75 deg to 135 deg
- rear_left: 135 deg to 180 deg
- rear: 150 deg to 210 deg
- rear_right: 180 deg to 225 deg
- right: 225 deg to 315 deg
- front_right: 315 deg to 360 deg and 0 deg to 30 deg

Some sectors overlap intentionally so both coarse front/rear clearance and finer side zones are available.

## Risk Score

Spatial awareness now computes `risk_score` from 0 to 100:

- SAFE: 0-24
- NOTICE: 25-49
- WARNING: 50-74
- DANGER: 75-100

The state exposes both `raw_risk_level` and `stable_risk_level`. `risk_level` follows the stable value.

## Hysteresis

Risk upgrades happen immediately. Downgrades are held briefly by `downgrade_hold_s` so one noisy LiDAR frame does not cause SAFE / WARNING / DANGER flicker.

## Main Rules

- LiDAR nearest <= danger threshold -> DANGER
- LiDAR nearest <= warning threshold -> WARNING
- LiDAR nearest <= notice threshold -> NOTICE
- YOLO person/bicycle/car/motorcycle/bus/truck + close front LiDAR -> WARNING or DANGER
- YOLO detection with far LiDAR -> NOTICE
- Head turning left + left/rear-left obstacle -> WARNING
- Head turning right + right/rear-right obstacle -> WARNING
- Voice stop/emergency -> DANGER
- Voice quiet -> suppress buzzer only

## Recommended Actions

`recommended_action` is one of:

- KEEP
- SLOW_DOWN
- LOOK_LEFT
- LOOK_RIGHT
- BRAKE
- CHECK_REAR
- STOP

## Alert Policy

- Front DANGER -> both motors strong + buzzer + red LED
- Front WARNING -> both motors medium + LED
- Rear-left WARNING -> left motor pulse, no buzzer by default
- Rear-right WARNING -> right motor pulse, no buzzer by default
- Rear DANGER -> both motors pulse, buzzer optional
- NOTICE -> LED or light short pulse
- SAFE -> off
- Voice quiet -> buzzer off, vibration/LED continue

## Legacy Fusion Gate

T-MINI PLUS LiDAR is the primary distance source when `lidar.enabled=true`. Legacy SDAM TOF and HLK-LD2410B radar remain in the project as optional modules, but they are not allowed to drive the main `spatial_awareness` risk by default.

Current default configuration:

```yaml
legacy_fusion:
  enabled: false
  allow_mock_risk: false
voice:
  mock_random_commands: false
```

With this default, a clear LiDAR scene stays SAFE/NOTICE even if a legacy mock TOF/RADAR sample happens to report a close object. To intentionally test the old sensors in fusion, set `legacy_fusion.enabled=true`. If the old sensors are still mock and should be allowed to affect risk for a demo, also set `legacy_fusion.allow_mock_risk=true`.

Mock voice commands still participate when explicitly supplied by scenario replay or keyboard input. Autonomous mock command cycling is disabled by default with `voice.mock_random_commands=false` so normal demos do not randomly trigger `stop` or other commands.
