# RC9 Calibration And Dataset Pipeline

## Calibration Flow

1. Run `scripts/visionguard_rc9_calibration_assistant.py`.
2. Collect a still H30 sample such as `normal_mount`.
3. Review suggested pitch/roll display offsets.
4. Use `--write-config` only when ready to save `configs/rc9_calibration.json`.

The yaw reference is display-only. It is not a safety or fusion input.

## Dataset Capture Flow

1. Run `scripts/visionguard_rc9_dataset_capture.py`.
2. Capture three-camera images and synchronized LiDAR/H30/G60 metadata.
3. Enable YOLO only when pseudo labels are desired.
4. Review the generated session under `datasets/visionguard/sessions/`.

## Pseudo Label Review Flow

1. Run `scripts/visionguard_rc9_pseudo_label_review.py --session <session>`.
2. Review `metadata/labels_review.csv`.
3. Labels start as `unreviewed`.
4. Auto-accepted labels are still not manual ground truth.

## YOLO Export Flow

1. Run `scripts/visionguard_rc9_export_yolo_dataset.py --session <session>`.
2. By default only `human_status=accepted` labels are exported.
3. Use `--allow-pseudo` only for software pipeline smoke tests.

## Avoiding False Claims

- Pseudo labels are not ground truth.
- YOLO export is not training.
- RC9 does not produce a dedicated VisionGuard model.
- mAP / precision / recall remain not verified until a labeled validation set exists.

Future training should use reviewed labels and a separate training script or toolchain. RC9 only prepares data.
