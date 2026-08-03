# Future Session Checklist

## Before changing code

- Read `AGENTS.md`.
- Read `docs/PROJECT_HANDOFF_SUMMARY.md`.
- Read `configs/hardware.yaml`.

Run:

```bash
source .venv/bin/activate
python scripts/visionguard_status_report.py
python scripts/run_visionguard_demo.py --duration 5 --no-hud
python -m pytest -q
```

## Confirm stable state

- `front_main` is `/dev/video4`.
- `rear_left` is `/dev/video0`.
- `rear_right` is `/dev/video2`.
- `yolo.mode` is `real`.
- YOLO model exists.
- `allowed_classes` exists.
- IMU/TOF/RADAR/VOICE are mock until hardware arrives.

## Before adding new hardware

- Create snapshot.
- Connect hardware powered off.
- Run independent test script.
- Only then change mode `mock -> real`.
- If failure, revert to mock.
