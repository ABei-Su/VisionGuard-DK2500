# VisionGuard RC2 INT8 Summary For Intel Cup

RC1 completed the current four-hardware software release candidate: three cameras, T-mini Plus LiDAR, OpenVINO NPU, final console, risk fusion, recording, reports, and release packaging.

RC2 completes Stage 3A for the current baseline: NNCF INT8 PTQ for the COCO baseline OpenVINO YOLO model.

## Hardware Scope

No new hardware is added. RC2 keeps:

- FRONT_MAIN `/dev/video0`
- REAR_LEFT `/dev/video2`
- REAR_RIGHT `/dev/video4`
- T-mini Plus LiDAR `/dev/ttyUSB0 @ 230400`

## Quantization

- Source FP model: `/home/su/桌面/visionguard/models/yolov8n_openvino_model/yolov8n.xml`
- INT8 model: `/home/su/桌面/visionguard/models/yolov8n_openvino_int8_rc2/yolov8n_int8.xml`
- Calibration images: 66
- NNCF: 3.2.0
- Status: SUCCESS

## Benchmark

- CPU FP: 30.53 ms, 32.76 FPS
- CPU INT8: 13.56 ms, 73.75 FPS
- NPU FP: 9.03 ms, 110.78 FPS
- NPU INT8: 8.16 ms, 122.59 FPS
- CPU FP -> NPU INT8 speedup: 3.74x

## Truthful Boundary

- INT8 target: **COCO baseline OpenVINO IR**
- Custom VisionGuard model trained: **NO**
- Manual ground truth: **NO**
- Accuracy loss from INT8: **not fully evaluated without labeled validation data**

## Conclusion

Stage 3A is complete for the current COCO baseline model. It is a runtime optimization step, not custom model training.
