# RC3 IMU Fusion Report

RC3 adds ESP32-BNO080 IMU posture awareness to the RC2 NPU INT8 console.

## IMU Role

The IMU currently provides:

- yaw / pitch / roll display
- IMU FPS and serial status
- motion state: stable, turning left, turning right, tilt left, tilt right, unknown
- future LiDAR angle-offset calibration support

## Risk Fusion Boundary

IMU does not independently trigger DANGER. The primary risk decision remains LiDAR + YOLO + TTC. If the rider is turning or the helmet is tilted, RC3 can add explanation text, but it does not override RC2 hazard logic.

## Voice USB

The voice module is probe-only. Protocol UNKNOWN is expected until the module documentation is confirmed.
