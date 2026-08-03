# H30 MINI USB IMU Bring-Up

The H30 MINI is planned as a USB Type-C serial IMU. It replaces the ESP32-BNO080 bridge as the default IMU route for RC4.

## Basic Checks

```bash
lsusb
ls -l /dev/serial/by-id
.venv/bin/python -m serial.tools.list_ports -v
bash scripts/probe_usb_roles_rc4.sh
```

## Probe

```bash
.venv/bin/python scripts/probe_h30mini_usb_imu.py --save-raw
```

The probe tries baud rates `115200, 921600, 460800, 230400, 9600` and detects JSON, CSV, WIT 0x55, wheeltec-style text, or unknown protocol. It does not send configuration commands.

## Test

```bash
.venv/bin/python scripts/test_h30mini_usb_imu.py --port auto --seconds 10
```

If the protocol is unknown, raw samples are kept in `data/serial_captures` so a parser can be added without guessing. H30 real validation is not claimed until real yaw/pitch/roll frames are parsed.

## Notes

- Do not use ESP32 for H30 MINI.
- Do not use DK-2500 GPIO/I2C.
- Do not use `/dev/ttyUSB0` because that is the LiDAR path.
- IMU mounting direction will need zero/offset calibration before road use.
