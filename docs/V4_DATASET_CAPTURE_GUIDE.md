# V4 Dataset Capture Guide

Recommended scenes:

- indoor_lab
- front_obstacle
- left_blind_zone
- right_blind_zone
- clutter_filter
- lidar_close
- low_light
- backlight

Suggested duration:

- smoke test: 10 seconds
- prototype scene: 60 seconds
- better coverage: 3-5 minutes per scene

Suggested save rate:

- default: 2 fps
- fast motion: 5 fps
- storage constrained: 1 fps

Command:

```bash
bash scripts/capture_v4_dataset.sh --scene indoor_lab --seconds 60 --fps-save 2
```

Session naming:

```text
v4_<scene>_<YYYYMMDD_HHMMSS>
```

To export to Windows, copy the session folder under `dataset/raw_v4/<session>`.

