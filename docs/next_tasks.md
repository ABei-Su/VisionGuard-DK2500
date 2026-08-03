# VisionGuard Next Tasks

## P0 Current Version Maintenance

- Do not break the three-camera mapping: `/dev/video4`, `/dev/video0`, `/dev/video2`.
- Do not break YOLO REAL on `front_main`.
- Keep YOLO `allowed_classes` enabled.
- Keep mock fallback paths working.
- Create a snapshot before every large change.

## P1 IMU I2C Recognition

- Wire BNO080/BNO085 to CON3 I2C0.
- Use 3.3V only.
- Run `python scripts/check_i2c_devices.py --scan-all --target 0x4a,0x4b`.
- Run `python scripts/test_bno080.py --mode real --bus 0 --address 0x4B`.
- Only after stable reads, change `imu.mode` from `mock` to `real`.

## P2 T-MINI PLUS Real Bring-up

- Keep `lidar.mode: mock` until hardware arrives.
- Start with USB-TTL at 230400 baud.
- Run `python scripts/test_tmini_plus_lidar.py --mode real --port /dev/ttyUSB0 --baud 230400`.
- Confirm real frame protocol before claiming parsed real scans.

## P3 LiDAR HUD Radar Map

- Use mock LiDAR first.
- Verify nearest distance, nearest zone, and sector minima.
- Calibrate `angle_offset_deg` after physical mounting.

## P4 Alert Real Hardware

- Use MOSFET/transistor driver modules.
- Start with `python scripts/test_alert.py --mode mock --pattern danger --dry-run`.
- Only enable GPIO pins after wiring and current limits are verified.

## P5 Voice Real Hardware

- Confirm USB/UART/I2C/I2S interface.
- Run `python scripts/test_voice.py --mode mock` first.
- Add real protocol only after module documentation is known.

## P6 Power And Helmet Integration

- Plan powered USB hub or dedicated 5V rail.
- Organize wire harness.
- Mount cameras, LiDAR, IMU, alert modules, and HUD wiring.
- Add vibration resistance, waterproofing, and heat management.
