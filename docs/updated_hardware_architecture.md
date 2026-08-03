# Updated VisionGuard Hardware Architecture

## Current Stable Base

- `front_main` REAL `/dev/video4`: front 95 deg main camera
- `rear_left` REAL `/dev/video0`: left rear 120 deg camera
- `rear_right` REAL `/dev/video2`: right rear 120 deg camera
- YOLO REAL on `front_main` only
- IMU / LiDAR / TOF / RADAR / VOICE / ALERT remain mock or legacy until hardware arrives

## Main Architecture

VisionGuard now uses this main architecture:

- Three USB cameras
- OpenVINO YOLO for front-main object detection
- T-MINI PLUS 360 deg 2D LiDAR as the main distance radar
- BNO080/BNO085 IMU for helmet attitude and head-turn state
- Voice module for commands and prompts
- Physical alert module with vibration motors, active buzzer, and LED
- Powered USB hub as needed during development

## Legacy Optional Modules

The old modules are not deleted, but they are no longer the main line:

- SDAM 22m TOF: legacy optional single-point distance sensor
- HLK-LD2410B: legacy optional human presence/micro-motion radar

They remain in software as mock/optional modules for future reuse.

## Development USB Allocation

Suggested development layout:

- USB1 -> `front_main`
- USB2 -> `rear_left`
- USB3 -> powered USB3.0 hub
  - `rear_right`
  - T-MINI PLUS USB-TTL
  - voice USB or USB-TTL

For stable demos, keep the three cameras on the most reliable USB ports possible.

## Engineering Hardware Requirements

- Powered USB3.0 hub is strongly recommended when adding LiDAR and voice devices.
- BNO080/BNO085 must use 3.3V and common GND.
- T-MINI PLUS power must follow its manual, likely 5V.
- Vibration motors, active buzzer, and LED loads must use MOSFET/transistor driver modules.
- Do not drive motors or buzzers directly from DK-2500 GPIO.
- All external modules connected to board IO must share ground.
