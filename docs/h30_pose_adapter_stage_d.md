# H30 Pose Adapter Stage D

This stage adds a read-only H30 pose adapter for display and validation only. It does not connect H30 to any VisionGuard main console or risk-fusion logic.

## Current Mapping

The current H30 / Yesense parser exposes `euler_raw`. Based on controlled orientation captures, the display mapping is:

- `pitch_deg = euler_raw[0]`
- `roll_deg = euler_raw[1]`
- `yaw_deg = euler_raw[2]`

`yaw_deg` is wrapped for display around `-180 / +180`, but it is not used for safety decisions.

## Observed Sign Convention

- front down -> pitch positive
- front up -> pitch negative
- left up -> roll positive
- right up -> roll negative
- horizontal rotation mainly changes yaw / heading-like `euler_raw[2]`

## Coordinate Frames

- H30 body frame from the manual: FLU
  - Forward
  - Left
  - Up
- Geographic frame: ENU
  - East
  - North
  - Up

## Current Safety Boundary

This stage is read-only display only.

- Do not connect H30 to the main program.
- Do not use H30 data in risk fusion.
- Do not trigger any safety alert from H30 data.
- Do not assume yaw is magnetically calibrated enough for safety decisions.
- Do not send configuration, flash/ROM save, firmware update, or output-rate commands.

## Before Helmet Integration

Before any future integration, confirm:

1. physical H30 installation direction on the helmet
2. pitch/roll/yaw behavior after mounting
3. axis remap between H30 FLU and helmet body frame
4. yaw/heading mode and magnetic calibration status
5. long-term static drift and vibration behavior
6. whether the current mounting needs a zero offset

## Test Command

```bash
.venv/bin/python scripts/test_h30_pose_adapter.py   --port /dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00   --baud 460800   --frames 120   --settle-seconds 0.5
```
