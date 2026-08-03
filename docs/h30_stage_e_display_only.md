# H30 Stage E Display Only

Stage E adds a standalone H30 pose display console. It is still outside the VisionGuard main console and outside risk fusion.

## Current Scope

- H30 is used only for read-only pose display.
- H30 does not affect `risk_score`.
- H30 does not trigger warnings, alerts, buzzer, voice, or vibration.
- The script does not send configuration commands.
- The script does not save Flash/ROM settings.
- The script does not change H30 output frequency.

## Pose Mapping

The current display mapping is based on Stage D orientation validation:

- `pitch = euler_raw[0]`
- `roll = euler_raw[1]`
- `yaw = euler_raw[2]`

Observed sign convention:

- front down -> pitch positive
- front up -> pitch negative
- left up -> roll positive
- right up -> roll negative
- horizontal rotation mainly changes yaw

## Coordinate Frames

- H30 body frame from the manual: FLU, meaning forward-left-up.
- Geographic frame: ENU, meaning east-north-up.

## Yaw Boundary

Yaw is displayed only. Magnetic calibration and heading mode are not yet confirmed enough for safety decisions.

## Future Integration Rules

Before H30 appears in any main UI/HUD, keep it behind an explicit feature flag. Before H30 can be used in risk fusion, design a dedicated strategy instead of directly feeding pitch, roll, or yaw into the existing risk logic.

Required before main integration:

1. confirm H30 physical mounting direction on the helmet
2. confirm axis remap after mounting
3. confirm yaw/heading mode and magnetic calibration state
4. confirm static and dynamic behavior under helmet vibration
5. design risk-fusion policy separately if H30 is ever used beyond display

## Test Command

```bash
.venv/bin/python scripts/visionguard_h30_pose_console.py   --port /dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00   --baud 460800   --seconds 10   --hz 5   --settle-seconds 0.5
```
