# ESP32 BNO080 Bridge

Use Arduino IDE or arduino-cli with **ESP32 Dev Module**.

## Wiring

- BNO080 VCC / 3V3 / VIN -> ESP32 3V3
- BNO080 GND -> ESP32 GND
- BNO080 SDA -> ESP32 GPIO21
- BNO080 SCL -> ESP32 GPIO22

Serial monitor: `115200` baud.

The scanner should find `0x4A` or `0x4B`.

## Serial Protocol

Commands:

- `PING` -> `PONG,ESP32_BNO080_BRIDGE`
- `INFO` -> firmware, pin, address, and IMU status line
- `ZERO` -> sets current yaw/pitch/roll as zero offset when orientation is available
- `SCAN` -> rescans I2C bus

Data format is JSON Lines:

```json
{"type":"imu","seq":1,"t_ms":12345,"yaw_deg":1.23,"pitch_deg":-0.45,"roll_deg":2.34,"ax_mps2":0.01,"ay_mps2":0.02,"az_mps2":9.80,"status":"OK"}
```

By default the sketch is an I2C scanner/status bridge. To enable actual orientation output, install `Adafruit_BNO08x`, set `USE_ADAFRUIT_BNO08X` to `1`, then rebuild.

## Troubleshooting

If 0x4A/0x4B is not found:

- Check 3.3V power.
- Check common GND.
- Check SDA/SCL are not swapped.
- Check BNO080 PS0/PS1 are in I2C mode.
- Check the module is not damaged.

Codex does not flash the ESP32; this folder only provides firmware source and bring-up notes.
