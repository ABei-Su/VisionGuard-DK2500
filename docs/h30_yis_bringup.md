# H30 Yesense Bringup Notes

This document records the current DK-2500 + H30 MINI USB IMU bring-up state. The H30 driver in this project is independent and read-only at this stage.

## Current H30 Device

- H30 by-id: `/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00`
- Current tty: `/dev/ttyACM0`
- Verified baud: `460800`
- `406800` produced no data on this DK-2500.
- At `460800`, the Yesense/YIS frame header `0x59 0x53` has been confirmed.
- Observed sample: 3 seconds read `45686` bytes, `0x59 0x53` count `682`, `payload_len=60`, expected frame length `67`.

## Current LiDAR Device

- T-mini Plus LiDAR by-id: `/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0`
- Current tty: `/dev/ttyUSB1`
- Baud: `230400`
- After H30 was connected, LiDAR retest passed: `packets=48`, `points=1702`, `bytes=5593`.

## Important Port Rules

- `/dev/ttyUSB0` is not H30.
- Do not assume `/dev/ttyUSB1` is H30; currently `/dev/ttyUSB1` is the LiDAR.
- Use `/dev/serial/by-id/...` paths whenever possible because ttyUSB/ttyACM numbering changes when USB devices are replugged.
- The H30 default in this project is by-id + `460800`, not `406800`.

## Current Scope

- This stage only adds an independent H30 / Yesense test driver.
- H30 is not connected to the main VisionGuard console.
- The old IMU implementation is not replaced.
- The driver is read-only and does not send configuration, flash, ROM save, or firmware update commands.
- Uploaded ROS/ROS2 packages are protocol references only; they are not copied into this non-ROS VisionGuard main project.

## YIS Frame Format Used Here

- Header: `0x59 0x53`
- `frame_id`: 2 bytes
- `payload_len`: 1 byte
- `payload`: `payload_len` bytes
- `checksum`: 2 bytes
- Total length: `2 + 2 + 1 + payload_len + 2`
- Payload is parsed as TLV: `DATA_ID, LEN, DATA`
- Multi-byte values are little-endian.

Recognized data IDs:

- `0x10` acceleration, len 12, int32 x/y/z, scale `1e-6`
- `0x20` gyro, len 12, int32 x/y/z, scale `1e-6`
- `0x30` mag_normalized, len 12, int32 x/y/z, scale `1e-6`
- `0x31` mag, len 12, int32 x/y/z, scale `1e-6`
- `0x40` euler, len 12, int32 x/y/z, scale `1e-6`; stored as `euler_raw`
- `0x41` quaternion, len 16, int32 q0/q1/q2/q3, scale `1e-6`

Unknown IDs are logged and do not stop parsing.

## Coordinate Notes

- H30 coordinates are FLU.
- Geographic coordinates are ENU.
- Before any future risk-fusion integration, confirm physical installation direction, Euler angle order, heading mode, and magnetic calibration state.
- `euler_raw` must not be used directly in the main fusion until those checks are complete.

## Test Commands

```bash
mkdir -p logs/h30_bringup

.venv/bin/python -m compileall src/visionguard/imu scripts/test_h30_yis.py   | tee logs/h30_bringup/compile_h30_yis.txt

.venv/bin/python scripts/test_h30_yis.py   --mode mock   --frames 5   | tee logs/h30_bringup/test_h30_yis_mock.txt

.venv/bin/python scripts/test_h30_yis.py   --mode real   --port /dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00   --baud 460800   --frames 20   --raw   | tee logs/h30_bringup/test_h30_yis_real_460800.txt

.venv/bin/python scripts/test_h30_yis.py   --mode real   --port /dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00   --baud 406800   --frames 5   --raw   | tee logs/h30_bringup/test_h30_yis_real_406800_negative.txt

.venv/bin/python scripts/test_tmini_plus_lidar.py   --mode real   --port /dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0   --baud 230400   --frames 5   | tee logs/h30_bringup/test_lidar_after_h30.txt
```

## Troubleshooting

If the parser prints `H30_NO_YIS_FRAME_FOUND`, common causes are:

- wrong port
- wrong baud
- disconnected cable
- permission issue
- H30 output mode changed from YIS binary

If LiDAR fails after H30 is connected, check that the LiDAR by-id path is still used and that no H30 test is opening the LiDAR serial device.
