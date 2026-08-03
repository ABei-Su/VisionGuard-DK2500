# RC4 USB Navigation Fusion Report

RC4 adds USB IMU and USB GPS software readiness on top of the RC2 NPU INT8 perception stack.

## Inputs

- LiDAR + YOLO + TTC remain the primary risk sources.
- H30 MINI IMU provides heading, tilt, gyro, and acceleration display.
- G60 GPS provides fix, latitude, longitude, speed, course, satellites, HDOP, and UTC time.
- Voice USB remains probe-only.

## Fusion Policy

IMU and GPS do not independently trigger DANGER. They enrich operator context:

- IMU turning/tilt can explain rider motion or helmet posture.
- GPS speed can show stopped/slow/moving/fast state.
- If LiDAR is close while moving, the UI can explain that the platform is moving with a close obstacle.

The main decision remains LiDAR + YOLO + TTC.
