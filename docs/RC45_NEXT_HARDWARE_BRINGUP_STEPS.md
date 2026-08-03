# RC4.5 Next Hardware Bring-Up Steps

Do not start with the full RC4.5 console after new hardware arrives. Probe devices one at a time.

## H30 MINI First Command

```bash
.venv/bin/python scripts/probe_h30mini_usb_imu.py --save-raw
```

Then:

```bash
.venv/bin/python scripts/test_h30mini_usb_imu.py --port auto --seconds 10
```

## G60 GPS First Command

```bash
.venv/bin/python scripts/probe_g60_usb_gps.py --save-raw
```

If indoor no-fix occurs, move to a window or outdoors:

```bash
.venv/bin/python scripts/test_g60_usb_gps.py --port auto --seconds 60
```

Only after both probes are understood, run:

```bash
.venv/bin/python scripts/visionguard_final_console_rc45_polished.py --display-scale 0.65 --yolo-mode auto --yolo-cameras all --yolo-device NPU --auto-device --class-profile riding --prefer-int8 --usb-imu-enable --gps-enable --voice-probe
```
