# H30 Stage F Optional Display

Stage F adds H30 pose as an optional display-only status item. It does not connect H30 data to the VisionGuard risk fusion, TTC, alert, YOLO, NPU, LiDAR, or camera paths.

## Defaults

- H30 display is disabled by default.
- When disabled, the wrapper does not open the H30 serial port.
- Missing H30 hardware must not crash the console/status wrapper.

## H30 Port

Default H30 by-id path:

```bash
/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00
```

Default baud:

```bash
460800
```

## Display Fields

When explicitly enabled with `--enable-h30-display`, the wrapper prints:

- `H30 pitch_deg`
- `H30 roll_deg`
- `H30 yaw_deg`
- `H30 valid`
- `H30_DISPLAY_ONLY=True`
- `H30_FUSION_ENABLED=False`
- `H30_ALERT_ENABLED=False`

## Mapping

Current Stage D/E mapping is:

- `pitch = euler_raw[0]`
- `roll = euler_raw[1]`
- `yaw = euler_raw[2]`

Yaw is wrapped for display only. It is not treated as a calibrated safety heading.

## Safety Boundary

Stage F is read-only and display-only:

- No H30 configuration commands are sent.
- No Flash/ROM save commands are sent.
- H30 data does not affect `risk_score`.
- H30 data does not trigger alerts.
- H30 data is not passed into risk fusion.

Future main-console integration should remain behind a feature flag until H30 installation direction, yaw calibration, and safety strategy are validated.
