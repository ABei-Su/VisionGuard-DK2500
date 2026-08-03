# RC2 INT8 Quantization Report

RC2 runs NNCF INT8 post-training quantization for the current COCO baseline YOLOv8n OpenVINO IR model.

Status: **SUCCESS**

Source model: `/home/su/桌面/visionguard/models/yolov8n_openvino_model/yolov8n.xml`

Output model: `/home/su/桌面/visionguard/models/yolov8n_openvino_int8_rc2/yolov8n_int8.xml`

Calibration dataset: `/home/su/桌面/visionguard/dataset/calibration_v4`

Calibration image count: **66**

Subset size used: **66**

Target device hint: **NPU**

NNCF version: `3.2.0`

OpenVINO version: `2024.6.0-17404-4c0f47d2335-releases/2024/6`

Basic PTQ does not need detection labels; it needs representative input images. RC2 therefore optimizes runtime performance but does not prove detection accuracy.

Current model type: **COCO BASELINE TEACHER**

Custom model trained: **NO**

Manual ground truth: **NO**

Message: NNCF INT8 PTQ completed for COCO baseline teacher.
