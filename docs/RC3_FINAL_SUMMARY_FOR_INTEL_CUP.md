# RC3 Final Summary For Intel Cup

RC2 completed the three-camera + LiDAR + OpenVINO NPU INT8 baseline. RC3 adds ESP32-BNO080 IMU posture sensing and USB voice-module probing without changing the stable perception stack.

## Current System

- Three cameras: front `/dev/video0`, left rear `/dev/video2`, right rear `/dev/video4`
- T-mini Plus LiDAR: `/dev/ttyUSB0` at 230400 baud
- YOLO OpenVINO INT8 model on NPU
- ESP32-BNO080 IMU bridge over USB serial
- Voice USB probe on the hub
- Console UI, headless logs, and demo recording

## Honest Boundaries

- The INT8 model is still a COCO baseline model, not a custom VisionGuard model.
- IMU is used for posture display and explanation enhancement, not as an independent danger trigger.
- Voice recognition and command control are not implemented in Stage 4A.
- Real road validation and custom training remain future work.
