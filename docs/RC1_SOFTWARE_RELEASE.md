# VisionGuard Software Final RC1

RC1 is the software release-candidate layer for the already running four-device VisionGuard demo. It does not add new hardware. It organizes the current three-camera, T-mini Plus LiDAR, OpenVINO NPU, YOLO, class filtering, TTC, risk fusion, UI, recording, and V4 no-manual-label pipeline into a reproducible delivery package.

## Current Hardware

- FRONT_MAIN: `/dev/video0`
- REAR_LEFT: `/dev/video2`
- REAR_RIGHT: `/dev/video4`
- T-mini Plus LiDAR: `/dev/ttyUSB0` at `230400`
- Camera capture: MJPG, 1280x720, 30 FPS

## Current Software

- Main RC1 entry: `scripts/visionguard_final_console_rc1.py`
- Stable base retained: `scripts/visionguard_final_console_v4.py`
- OpenVINO NPU is the default device.
- If NPU is not visible, RC1 falls back to CPU and displays fallback status.

## Current Model

The model is still `models/yolov8n_openvino_model/yolov8n.xml`.

Status: **COCO BASELINE TEACHER**.

Custom VisionGuard model training: **NOT YET**.

## Run

```bash
bash scripts/run_rc1_npu_demo.sh
```

## Record

```bash
bash scripts/record_rc1_npu_demo.sh
```

Outputs:

- `data/demo_recordings/visionguard_rc1_npu_demo.mp4`
- `data/demo_recordings/visionguard_rc1_npu_demo.jpg`

## Data Pipeline

RC1 keeps the V4 no-manual-label pipeline:

- raw capture
- pseudo labeling
- pseudo-label quality filtering
- YOLO pseudo dataset export
- NNCF calibration set generation
- replay and no-label evaluation

Pseudo labels are not ground truth. No-label evaluation cannot produce true precision/recall.

## NNCF Status

The INT8 quantization pipeline is prepared. If `nncf` is not installed, the quantization script reports `NNCF_NOT_INSTALLED` and does not install packages.

## Boundary

RC1 is a software final release candidate for the current four hardware devices only. It does not connect ESP32, IMU, buzzer, vibration motor, voice module, display screen, or ROS.

