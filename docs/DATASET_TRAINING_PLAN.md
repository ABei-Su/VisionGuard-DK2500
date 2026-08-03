# Dataset Training Plan

The current VisionGuard model is a COCO YOLO baseline with a riding-safety filter. It is useful for engineering demos, but it is not a trained VisionGuard-specific model.

## Why COCO Is Not Enough

COCO detects common objects such as `tv`, `toilet`, `chair`, and `keyboard`. These classes are not meaningful riding hazards and can create noisy UI output or misleading fusion results.

The V3 baseline filters them out, but filtering is not the same as training a domain model. Dedicated classes such as `opening_door`, `e_bike`, and `scooter` require VisionGuard-specific data collection and labeling.

## Current Inference Classes

High-risk classes:

- `person`
- `bicycle`
- `motorcycle`
- `car`
- `bus`
- `truck`

Medium-risk classes:

- `dog`
- `cat`
- `traffic light`
- `stop sign`

## Future Custom Training Classes

- `pedestrian`
- `cyclist`
- `motorcyclist`
- `e_bike`
- `scooter`
- `car`
- `bus`
- `truck`
- `opening_door`
- `parked_car_door`
- `static_obstacle`
- `cone`
- `barrier`
- `dog`
- `unknown_obstacle`

## Collection Scenarios

Recommended scenes:

- static lab setup
- indoor corridor
- parking lot
- roadside parked vehicles
- opening-door simulation
- left-rear approaching target
- right-rear approaching target
- night
- backlight
- rain or low-visibility supplement if available

Recommended scale:

- prototype: 300-500 images per class
- better: 1000+ images per class
- long-tail: separate night/backlight/rain/occlusion supplements

## Raw Capture

```bash
.venv/bin/python scripts/capture_visionguard_dataset.py \
  --seconds 60 \
  --fps-save 2 \
  --scene indoor_lab \
  --session-name lab_static_001 \
  --headless
```

Output:

- `dataset/raw/<session>/front/*.jpg`
- `dataset/raw/<session>/left/*.jpg`
- `dataset/raw/<session>/right/*.jpg`
- `dataset/raw/<session>/lidar/*.json`
- `dataset/raw/<session>/metadata.json`

Use CVAT or Label Studio for annotation.

## Export Skeleton For YOLO

```bash
.venv/bin/python scripts/export_dataset_frames.py \
  --input dataset/raw/lab_static_001 \
  --output dataset/yolo
```

This creates:

- `dataset/yolo/images/train`
- `dataset/yolo/images/val`
- `dataset/yolo/labels/train`
- `dataset/yolo/labels/val`
- `dataset/yolo/data.yaml`

The label files are intentionally empty placeholders. Manual labeling is still required.

## Training And Export Route

Training is not recommended on DK-2500. Use a GPU PC or server:

1. collect raw data on VisionGuard hardware
2. label data in CVAT/Label Studio
3. train or fine-tune YOLO on GPU workstation
4. export ONNX
5. export or convert to OpenVINO IR
6. run NNCF INT8 quantization with a calibration set
7. benchmark CPU/GPU/NPU
8. deploy the selected OpenVINO IR model back to DK-2500

Current stage:

- OpenVINO COCO baseline: done
- riding-safety filter: done
- VisionGuard custom dataset: started by tooling
- custom model training: NOT YET
- NNCF INT8 quantization: NOT YET

