# Stage 4B USB IMU/GPS Plan

Stage 4B / RC4 moves the navigation route away from ESP32-BNO080 as the main path. The new planned hardware uses finished USB modules:

- WHEELTEC / Wit H30 MINI metal-shell 9-axis IMU over USB Type-C.
- WHEELTEC / Wit G60 GPS/BeiDou multi-mode positioning module over USB.

No DK-2500 GPIO, no DK-2500 I2C, and no ESP32 bridge are required for RC4.

## Current Target Topology

- front_main: `/dev/video0`
- rear_left: `/dev/video2`
- rear_right: `/dev/video4`
- T-mini Plus LiDAR: `/dev/ttyUSB0`
- H30 MINI: USB serial auto-detect after arrival
- G60 GPS: USB serial auto-detect after arrival
- Voice USB: probe only, protocol unknown

## Software Prepared Before Hardware Arrival

RC4 includes USB role discovery, read-only serial sampling, H30 multi-protocol parsers, G60 NMEA parser, mock data, RC4 console overlay, recording, acceptance, and release export.

## Hardware Arrival Test Order

1. Plug H30 MINI only and run:
   `.venv/bin/python scripts/probe_h30mini_usb_imu.py --save-raw`
2. If yaw/pitch/roll parse correctly:
   `.venv/bin/python scripts/test_h30mini_usb_imu.py --port auto --seconds 10`
3. Plug G60 GPS and run:
   `.venv/bin/python scripts/probe_g60_usb_gps.py --save-raw`
4. If indoor GPS has no fix, move near window or outdoors:
   `.venv/bin/python scripts/test_g60_usb_gps.py --port auto --seconds 60`
5. Run full RC4:
   `bash scripts/run_rc4_usb_nav_npu_int8_demo.sh`
