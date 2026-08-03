# T-MINI PLUS LiDAR Bring-up

## Current Role

T-MINI PLUS is the main distance-sensing radar for VisionGuard. It replaces most of the previous SDAM single-point TOF and HLK-LD2410B obstacle sensing plan.

Current status: software framework, mock scans, sector summary, smoothing, and HUD/status integration are ready. Real hardware has not arrived yet, so `lidar.mode` must remain `mock`.

## Interface Plan

- Development interface: USB-TTL serial adapter
- Default UART baudrate: 230400
- Default software port: `/dev/ttyUSB0`
- Power: confirm the module manual, expected 5V for many LiDAR modules
- UART wiring: module TX -> adapter/board RX, module RX -> adapter/board TX, common GND
- Later migration: possible CON3 UART after IO voltage and protocol are confirmed

## Angle Convention And Calibration

Software convention:

- 0 deg = front
- 90 deg = left
- 180 deg = rear
- 270 deg = right

If physical mounting does not align with 0 deg forward, adjust:

```yaml
lidar:
  angle_offset_deg: 0
```

Positive offsets rotate measured points in software. Calibrate this only after the LiDAR is mounted on the helmet.

## Sector Definitions

- front: -30 deg to +30 deg
- front_left: 30 deg to 75 deg
- left: 75 deg to 135 deg
- rear_left: 135 deg to 180 deg
- rear: 150 deg to 210 deg
- rear_right: 180 deg to 225 deg
- right: 225 deg to 315 deg
- front_right: 315 deg to 360 deg and 0 deg to 30 deg

## Mock Test

```bash
source .venv/bin/activate
python scripts/test_tmini_plus_lidar.py --mode mock --frames 5
python scripts/test_tmini_plus_lidar.py --mode mock --scenario noisy_lidar --frames 10
python scripts/test_tmini_plus_lidar.py --mode mock --scenario rear_left_vehicle_approaching --frames 10
```

## Real Bring-up Later

After wiring T-MINI PLUS through USB-TTL:

```bash
python scripts/check_uart_devices.py
python scripts/test_tmini_plus_lidar.py --mode real --port /dev/ttyUSB0 --baud 230400
```

If bytes are received but no scan is parsed, that is expected until the vendor frame protocol is confirmed.

## Common Faults

- No `/dev/ttyUSB*`: check USB-TTL adapter and cable.
- Permission denied: add user to `dialout` and log in again.
- No bytes: check power, GND, TX/RX crossing, and baudrate.
- Bad or unstable distance: verify protocol parser, max distance filter, and angle offset.
- Wrong direction on HUD: calibrate `angle_offset_deg`.

## Rollback

Keep or restore:

```yaml
lidar:
  mode: mock
```
