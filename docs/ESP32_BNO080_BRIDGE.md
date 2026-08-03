# ESP32 BNO080 Bridge

The ESP32 bridge reads BNO080 over I2C and emits JSON Lines over USB serial. It uses no Wi-Fi and no Bluetooth.

## Serial Commands

- `PING` -> `PONG,ESP32_BNO080_BRIDGE`
- `INFO` -> firmware version, pins, IMU address, and status
- `ZERO` -> stores current yaw/pitch/roll as runtime zero in firmware

## JSON Lines Format

```json
{"type":"imu","seq":1,"t_ms":12345,"yaw_deg":1.23,"pitch_deg":-0.45,"roll_deg":2.34,"ax_mps2":0.01,"ay_mps2":0.02,"az_mps2":9.80,"status":"OK"}
```

If the BNO080 is detected but orientation code is not enabled, the firmware emits:

```json
{"type":"imu_status","status":"BNO080_FOUND_LIBRARY_NOT_READY","addr":"0x4A"}
```

## DK-2500 Parsing

`src/visionguard/imu/esp32_bno080_serial.py` auto-detects the bridge by PING/INFO. It does not identify a port by tty number alone and avoids the LiDAR serial path.

ESP32 is an independent USB device. The voice module stays on the USB Hub and is not connected to ESP32.
