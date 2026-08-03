# VisionGuard Algorithm Final V3

`scripts/visionguard_final_console_v3.py` is the final engineering console for the current VisionGuard hardware demo. It combines:

- three USB cameras
- T-mini Plus LiDAR
- OpenVINO YOLO baseline
- riding-safety class filtering
- per-camera tracking
- LiDAR sector filtering
- sector-level TTC
- final risk fusion
- product-style 1920x1080 UI
- headless recording
- NPU diagnostics and benchmark tooling
- dataset capture and replay/evaluation tooling

## Honest Model Status

The current model is:

```text
MODEL: COCO BASELINE
CUSTOM MODEL: NOT LOADED
CUSTOM TRAINING: NOT YET
```

The class filter suppresses irrelevant COCO classes, but this is not the same as a trained VisionGuard safety model.

## Final Console

Recommended run:

```bash
.venv/bin/python scripts/visionguard_final_console_v3.py \
  --display-scale 0.65 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --class-profile riding \
  --front-yolo-every-n 3 \
  --rear-yolo-every-n 8
```

Headless smoke test:

```bash
.venv/bin/python scripts/visionguard_final_console_v3.py \
  --headless \
  --seconds 15 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --class-profile riding
```

## Algorithm Layers

Perception layer:

- OpenVINO YOLO baseline
- riding-safety domain filter
- blocked COCO classes removed

Tracking layer:

- per-camera IoU tracker
- stable tracks require repeated hits
- front, left, and right trackers are independent

LiDAR layer:

- T-mini Plus LiDAR real scan
- point filtering below `min_distance_mm`
- percentile-based sector distance
- smoothed sector distances

TTC layer:

- sector-level distance history
- approach speed in mm/s
- TTC warning/danger thresholds

Decision layer:

- LiDAR is primary
- YOLO confirms visual target
- TTC can raise risk for rapidly approaching objects
- state hold and score smoothing are inherited through the fusion layer

## UI Fields

The V3 UI explicitly displays:

- `OpenVINO Device`
- `NPU`
- `Model`
- `Safety Profile`
- `Custom Model`
- `LiDAR`
- `Three-Cam`
- `RISK DECISION`
- `STATUS`
- `SCORE`
- `ACTION`
- `REASON`
- `SECTOR`
- `OBJECT`
- `TTC`

## Recording

```bash
.venv/bin/python scripts/visionguard_final_console_v3.py \
  --headless \
  --seconds 10 \
  --yolo-mode mock \
  --yolo-cameras all \
  --record \
  --record-path data/demo_recordings/test_final_v3_mock.mp4 \
  --save-screenshot \
  --screenshot-path data/demo_recordings/test_final_v3_mock.jpg
```

## Replay And Evaluation

Replay:

```bash
.venv/bin/python scripts/replay_visionguard_logs.py \
  --session dataset/raw/smoke_test \
  --output-log reports/visionguard_replay.jsonl \
  --headless
```

Evaluate:

```bash
.venv/bin/python scripts/evaluate_risk_fusion.py \
  --log reports/visionguard_replay.jsonl
```

Without ground truth, evaluation produces summary statistics only.

