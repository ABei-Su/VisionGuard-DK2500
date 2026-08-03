# VisionGuard Algorithm V2

`scripts/visionguard_operator_console_v2.py` is the algorithm-focused Operator Console for the VisionGuard demo. It keeps the stable three-camera, LiDAR, and OpenVINO paths, then adds riding-safety class filtering, temporal tracking, LiDAR confirmation, TTC estimation, and demo recording.

## Goal

V2 moves the demo from generic COCO object display toward riding-safety perception:

- keep only relevant road and riding hazards by default
- suppress indoor false positives such as `tv`, `toilet`, `chair`, and `keyboard`
- run optional YOLO on front, left, right, or all cameras with round-robin scheduling
- use LiDAR as the primary distance/risk source
- use YOLO as visual confirmation
- require temporally stable tracks before they affect risk
- estimate approaching trend and TTC from LiDAR sector distance history

Existing stable scripts are preserved:

- `scripts/test_threecam_lidar_coexist.py`: hardware self-test
- `scripts/visionguard_hud_threecam_lidar.py`: stable three-camera + LiDAR HUD
- `scripts/visionguard_hud_threecam_lidar_yolo.py`: stable front-camera YOLO HUD
- `scripts/visionguard_operator_console.py`: first Operator Console

## Class Filtering

The default profile is `--class-profile riding`.

High-risk classes are shown and used for risk fusion:

- `person`
- `bicycle`
- `motorcycle`
- `car`
- `bus`
- `truck`

Medium-risk classes are shown, but they do not directly create `DANGER`:

- `dog`
- `cat`
- `traffic light`
- `stop sign`

Blocked classes are not drawn and never affect risk in riding mode:

- `tv`
- `toilet`
- `chair`
- `couch`
- `bed`
- `dining table`
- `laptop`
- `keyboard`
- `mouse`
- `remote`
- `book`
- `cup`
- `bottle`
- `bowl`
- `sink`
- `refrigerator`
- `oven`
- `microwave`
- `potted plant`
- `cell phone`
- `handbag`
- `backpack`
- `umbrella`

These classes are filtered because the OpenVINO model is a general COCO model. Indoor objects can look impressive in a lab, but they are not useful for two-wheel riding safety and can make the demo look noisy or misleading.

Per-class confidence thresholds are applied after YOLO:

- `person`, `bicycle`, `motorcycle`: `0.35`
- `car`, `bus`, `truck`: `0.40`
- `dog`, `cat`: `0.45`
- `traffic light`, `stop sign`: `0.50`

Profiles:

- `riding`: only high/medium riding-safety classes are shown
- `indoor_debug`: shows more non-blocked classes for lab testing
- `all`: displays all YOLO classes and marks the UI as `DEBUG ALL CLASSES`; risk fusion still only uses safety classes

## LiDAR + YOLO Fusion

LiDAR is the primary risk source:

- `nearest <= critical_mm`: `DANGER`, score about `95`
- `nearest <= danger_mm`: `DANGER`, score about `85`
- `nearest <= warn_mm`: `WARNING`, score about `60`
- `nearest > warn_mm`: `SAFE`, score about `20`
- no distance: `UNKNOWN`

YOLO confirms the visual target:

- LiDAR `DANGER` + stable high-risk object: `close obstacle with visual target`
- LiDAR `WARNING` + matching-sector object: upgrade to `DANGER`
- LiDAR `SAFE` + high-risk object: normally stays safe; large front object can become `WARNING`
- LiDAR `UNKNOWN` + high-risk object: `WARNING`
- medium-risk objects are displayed but never directly create `DANGER`
- blocked classes never affect risk

Camera-sector mapping:

- front camera: `FRONT`
- rear-left camera: `LEFT`
- rear-right camera: `RIGHT`
- `BACK`: either rear camera can support the risk explanation

## TTC

The TTC estimator keeps recent sector distance history for `FRONT`, `LEFT`, `RIGHT`, and `BACK`.

It estimates:

```text
relative_speed_mm_s = (old_distance - new_distance) / dt
ttc_sec = current_distance / relative_speed_mm_s
```

Only positive approach speed above `50 mm/s` is treated as approaching. At least 3 history samples are required.

Risk thresholds:

- `ttc <= --ttc-danger-sec`: `DANGER`
- `ttc <= --ttc-warning-sec`: `WARNING`

## YOLO Scheduling

V2 supports:

- `--yolo-cameras front`
- `--yolo-cameras left`
- `--yolo-cameras right`
- comma combinations
- `--yolo-cameras all`

Scheduling is round-robin:

- each main loop submits at most one camera for YOLO
- front uses `--front-yolo-every-n`
- left/right use `--rear-yolo-every-n`
- `--max-yolo-fps` limits total inference submissions
- detections are reused until `--detection-ttl-sec`

## Temporal Tracker

Each camera has a lightweight IoU tracker:

- tracks match by class and box IoU
- a track becomes stable after `--min-track-hits`
- old tracks expire after `--track-timeout-sec`
- only stable tracks affect risk when `--temporal-filter` is enabled

This suppresses single-frame false positives.

## Recommended Commands

Stable riding-safety detection:

```bash
.venv/bin/python scripts/visionguard_operator_console_v2.py \
  --display-scale 0.75 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --class-profile riding \
  --front-yolo-every-n 3 \
  --rear-yolo-every-n 8
```

If false positives are still high:

```bash
.venv/bin/python scripts/visionguard_operator_console_v2.py \
  --display-scale 0.75 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-conf 0.45 \
  --min-track-hits 3 \
  --class-profile riding
```

If the console is slow:

```bash
.venv/bin/python scripts/visionguard_operator_console_v2.py \
  --display-scale 0.60 \
  --yolo-mode auto \
  --yolo-cameras front \
  --yolo-device CPU \
  --class-profile riding \
  --max-yolo-fps 8 \
  --rear-yolo-every-n 12
```

## Recording

```bash
.venv/bin/python scripts/visionguard_operator_console_v2.py \
  --seconds 30 \
  --display-scale 0.75 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --class-profile riding \
  --record \
  --record-path data/demo_recordings/visionguard_algorithm_v2.mp4 \
  --save-screenshot \
  --screenshot-path data/demo_recordings/visionguard_algorithm_v2.jpg
```

Headless recording:

```bash
.venv/bin/python scripts/visionguard_operator_console_v2.py \
  --headless \
  --seconds 30 \
  --yolo-mode auto \
  --yolo-cameras all \
  --yolo-device CPU \
  --class-profile riding \
  --record \
  --record-path data/demo_recordings/visionguard_algorithm_v2_headless.mp4
```

## Tuning Notes

If irrelevant classes appear, keep `--class-profile riding`, raise `--yolo-conf`, or add class names to `--blocked-classes`.

If real hazards are missed, lower `--yolo-conf`, reduce `--min-track-hits`, or use `--class-profile indoor_debug` temporarily for lab checks.

If CPU load is high, prefer `--yolo-cameras front`, increase `--rear-yolo-every-n`, lower `--max-yolo-fps`, or reduce `--display-scale`.

