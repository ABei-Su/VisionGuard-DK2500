# VisionGuard Software Final RC1 Summary For Intel Cup

## Project Goal

VisionGuard is an omni-directional AI situation-awareness helmet prototype for riding safety.

## Completed RC1 Scope

Three USB cameras, T-mini Plus LiDAR, OpenVINO YOLO, NPU deployment, safety class filtering, tracking, TTC, LiDAR fusion, final console UI, recording, and no-manual-label data pipeline are integrated in software.

## Hardware

front_main=/dev/video0, rear_left=/dev/video2, rear_right=/dev/video4, T-mini Plus LiDAR=/dev/ttyUSB0 @ 230400.

## OpenVINO NPU

Available devices: CPU, NPU.

CPU avg latency=30.936742200007455 ms, FPS=32.32402408550177.

NPU avg latency=9.022713166662774 ms, FPS=110.83140752992256.

NPU speedup=3.43x.

## Algorithm

Current model: COCO BASELINE TEACHER. RC1 adds riding safety class filtering, blocked-class suppression, per-camera tracking, sector LiDAR fusion, TTC trend estimation, and decision-level risk output.

## UI And Recording

RC1 supports GUI, headless operation, final canvas recording, screenshot saving, live JSONL metrics, and release packaging.

## Data Pipeline

No-manual-label pipeline is ready: raw capture, pseudo labeling, quality filtering, YOLO pseudo dataset export, calibration set generation, replay, and no-label evaluation.

## NNCF Status

NNCF INT8 quantization pipeline is prepared. Execution is pending `nncf` installation unless the current environment already provides it.

## Truthful Boundaries

Custom VisionGuard model: NOT YET.

Manual ground truth: NOT YET.

Precision/recall/mAP: NOT AVAILABLE without labels.

Pseudo labels are not ground truth.

## Next Stage

Collect real riding scenes, review a small pseudo-label subset manually, train a custom model on a GPU PC, export OpenVINO IR, run NNCF INT8 PTQ, and later add physical alert hardware only after independent bring-up.

## Conclusion

Current four-hardware software demo can be considered Software Final RC1 ready. Dedicated custom model training is not complete.
