# RC3 Limitations

- BNO080 is connected through an ESP32 serial bridge, not DK-2500 direct I2C.
- IMU currently provides yaw/pitch/roll display and light fusion context only.
- IMU does not independently trigger DANGER.
- Voice USB is detection-only; protocol and semantic recognition are not implemented.
- The current INT8 model is COCO baseline INT8, not a custom VisionGuard trained model.
- Real road validation is not complete.
- ESP32 firmware must be flashed before IMU yaw/pitch/roll can be confirmed.
