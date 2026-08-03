# Stage 4A IMU Bring-Up

Stage 4A adds an ESP32-WROOM + BNO080 IMU bridge to the existing VisionGuard RC2 INT8 baseline. It does not change the three cameras, T-mini Plus LiDAR, OpenVINO NPU, or INT8 model.

## Why ESP32 Bridge

The DK-2500 direct I2C route did not become the active BNO080 path. Stage 4A uses ESP32 as a USB serial bridge: ESP32 scans and reads BNO080 over I2C, then DK-2500 reads yaw/pitch/roll over USB serial.

## Current USB Topology

- front_main stays `/dev/video0`.
- USB Hub contains rear_left `/dev/video2`, rear_right `/dev/video4`, T-mini Plus LiDAR `/dev/ttyUSB0`, and the USB voice module.
- ESP32-WROOM uses a separate DK-2500 USB port.
- Voice USB is not connected to ESP32.

## Wiring

- BNO080 VCC / 3V3 / VIN -> ESP32 3V3
- BNO080 GND -> ESP32 GND
- BNO080 SDA -> ESP32 GPIO21
- BNO080 SCL -> ESP32 GPIO22

## Flash Firmware

Open `firmware/esp32_bno080_bridge/esp32_bno080_bridge.ino` in Arduino IDE, choose ESP32 Dev Module, and upload. Serial monitor baud is 115200. A healthy bridge should answer `PING` with `PONG,ESP32_BNO080_BRIDGE`.

## Test On DK-2500

```bash
bash scripts/probe_usb_peripherals_stage4a.sh
.venv/bin/python scripts/probe_esp32_imu_serial.py
.venv/bin/python scripts/test_esp32_bno080_imu.py --port auto --seconds 10 --show-raw
```

## Common Issues

- ESP32 serial not found: check USB cable, board driver, and permissions.
- BNO080 not found at `0x4A` or `0x4B`: check 3.3V, GND, SDA/SCL, and PS0/PS1 I2C mode.
- LiDAR accidentally probed as IMU: RC3 excludes `/dev/ttyUSB0` and requires PING handshake.
- Only scanner status but no orientation: enable a supported BNO080 Arduino library in the firmware.
