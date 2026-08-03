# G60 Stage B Recording and Fix Watch

Stage B adds independent G60 GNSS recording and open-sky fix validation tools. It does not connect G60 to RC5 and does not participate in risk fusion or alerts.

## Scope

- `scripts/record_g60_gnss_csv.py` records parsed GNSS state to CSV.
- `scripts/g60_fix_watch.py` prints one-line fix status each second and reports first fix if it appears.
- Both tools are read-only and send no GNSS configuration commands.

## Indoor No-Fix

Indoor no-fix is normal. Typical values are:

- `fix_quality=0`
- `rmc_status=V`
- `fix_valid=False`
- `num_satellites=0`

`ANTENNA OK` means the antenna is connected; it does not mean a position fix is available.

## Open-Sky Test Method

For the first real positioning test:

1. Put the antenna facing upward.
2. Move to an outdoor/open-sky area.
3. Keep away from metal covers, buildings, cables, and vehicle roofs.
4. Wait patiently; cold start can take tens of seconds.
5. Watch `satellites_in_view`, `fix_quality`, `rmc_status`, and `fix_valid`.

Use:

```bash
.venv/bin/python scripts/g60_fix_watch.py --seconds 120
```

## Data Use

G60 provides GNSS position and motion data:

- latitude / longitude
- speed
- course
- trajectory recording

G60 does not replace H30. It does not provide helmet attitude.

## Safety Boundary

Before any RC5 integration, complete open-sky fix validation. Do not use no-fix data for localization fusion. Stage B does not modify H30, LiDAR, YOLO, risk, TTC, or alert logic.
