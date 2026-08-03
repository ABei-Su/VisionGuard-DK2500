# G60 GPS USB Bring-Up

The G60 GPS/BeiDou module is planned as a USB serial GNSS source. RC4 prioritizes standard NMEA 0183 parsing.

## Check USB

```bash
lsusb
ls -l /dev/serial/by-id
.venv/bin/python -m serial.tools.list_ports -v
```

## Probe NMEA

```bash
.venv/bin/python scripts/probe_g60_usb_gps.py --save-raw
```

Supported sentences include GGA, RMC, VTG, GSA, and GSV with GP/GN/BD prefixes.

## Indoor No Fix

Indoor `NO_FIX` is not a hardware failure if NMEA data is present. Move to a window or outdoors and test for 60 seconds:

```bash
.venv/bin/python scripts/test_g60_usb_gps.py --port auto --seconds 60
```

RC4 uses GPS speed/course for display and future logging. GPS does not independently trigger DANGER.
