# Final Acceptance Checklist

This checklist separates the four-hardware engineering demo from future custom-model training.

## Hardware Mapping

- front_main: `/dev/video0`
- rear_left: `/dev/video2`
- rear_right: `/dev/video4`
- T-mini Plus LiDAR: `/dev/ttyUSB0`
- LiDAR baud: `230400`

Camera capture must remain:

- FOURCC: `MJPG`
- width: `1280`
- height: `720`
- fps: `30`

## Preserve Stable Scripts

Do not delete or overwrite:

- `scripts/test_threecam_lidar_coexist.py`
- `scripts/visionguard_hud_threecam_lidar.py`
- `scripts/visionguard_hud_threecam_lidar_yolo.py`
- `scripts/visionguard_operator_console.py`
- `scripts/visionguard_operator_console_v2.py`
- `scripts/run_visionguard_demo.py`

## Required Checks

Syntax:

```bash
python3 -m compileall -q src scripts tests
```

OpenVINO probe:

```bash
.venv/bin/python scripts/probe_openvino_devices.py
```

CPU benchmark:

```bash
.venv/bin/python scripts/benchmark_openvino_devices.py --device CPU --iters 50
```

Final Console:

```bash
.venv/bin/python scripts/visionguard_final_console_v3.py --headless --seconds 15 --yolo-mode off
.venv/bin/python scripts/visionguard_final_console_v3.py --headless --seconds 15 --yolo-mode mock --yolo-cameras all --class-profile riding
.venv/bin/python scripts/visionguard_final_console_v3.py --headless --seconds 15 --yolo-mode auto --yolo-cameras all --yolo-device CPU --class-profile riding
```

Dataset smoke test:

```bash
.venv/bin/python scripts/capture_visionguard_dataset.py \
  --seconds 10 \
  --fps-save 2 \
  --scene indoor_lab \
  --session-name smoke_test
```

Recording smoke test:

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

## Acceptance Statements

Four-hardware engineering demo can be considered complete when:

- three cameras stream at the confirmed mapping and settings
- LiDAR opens, scans, and closes safely
- OpenVINO CPU baseline runs
- Final Console V3 shows filtered riding-safety detections
- recording works in headless mode
- dataset capture writes images and LiDAR JSON

Custom algorithm training is complete only when:

- VisionGuard dataset is collected and labeled
- a custom model is trained
- custom model is exported to ONNX/OpenVINO IR
- optional NNCF INT8 quantization is benchmarked
- validation metrics are documented

Current custom training status: `NOT YET`.

