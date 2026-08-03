# T-MINI PLUS USB Bring-up Notes

## Current Verified Hardware

- Device: T-MINI PLUS 360 degree 2D LiDAR
- USB-UART chip: CP2102 / CP210x
- `lsusb` expected entry: `10c4:ea60 Silicon Labs CP210x UART Bridge`
- Linux device: `/dev/ttyUSB0`
- Stable serial baudrate: `230400`
- Start scan command: `A5 60`
- Stop scan command: `A5 65`
- Current raw read verification: 1024 bytes received
- Observed raw hex begins with descriptor/data such as:

```text
a5 5a 05 00 00 40 81 ... aa 55 ...
```

`a5 5a ...` is the response descriptor area. The real point-cloud stream is parsed from `AA 55` packets.

## Device Discovery

```bash
lsusb
ls -l /dev/serial/by-id/
ls -l /dev/ttyUSB*
```

Expected result:

```text
10c4:ea60 Silicon Labs CP210x UART Bridge
/dev/serial/by-id/... -> ../../ttyUSB0
```

## Independent Mock Test

This does not need real hardware:

```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
python scripts/test_tmini_plus_lidar.py --mode mock --seconds 3
```

## Independent Real Test

This test does not touch cameras, YOLO, HUD, or the main demo. It opens only `/dev/ttyUSB0`, sets DTR, sends stop/start scan, parses `AA 55` packets, and sends stop on exit.

```bash
cd /home/su/桌面/visionguard
source .venv/bin/activate
python scripts/test_tmini_plus_lidar.py --mode real --port /dev/ttyUSB0 --baud 230400 --seconds 8
```

Expected log once per second:

```text
packets=<n> points=<n> nearest_mm=<n> front_mm=<n> left_mm=<n> right_mm=<n> back_mm=<n>
```

## Serial Sequence Implemented

Real mode does this sequence:

1. Open `/dev/ttyUSB0` at `230400`.
2. Set `DTR=True`.
3. Send stop scan command: `A5 65`.
4. Clear input/output buffers.
5. Send start scan command: `A5 60`.
6. Read UART bytes and parse `AA 55` point packets.
7. On exit, always send `A5 65` before closing the port.

## Notes

- The parser currently follows the observed `AA 55` packet layout: header, CT, sample count, first angle, last angle, checksum, then `quality + uint16 distance` samples.
- Each point sample is 3 bytes. Distances are decoded as `raw / 4.0` millimeters.
- Angles are interpolated from first angle to last angle.
- The module is independent for bring-up. It is not force-connected to `run_visionguard_demo.py`.

## Troubleshooting

- Permission denied: add the user to `dialout`, then relogin or reboot.
- No `/dev/ttyUSB0`: check USB cable, CP2102 enumeration, and `dmesg -w`.
- Packets stay zero but bytes increase: save a raw hex sample and adapt the packet parser to the exact vendor frame format.
- No bytes: verify baudrate `230400`, DTR, wiring/module power, and start command `A5 60`.
