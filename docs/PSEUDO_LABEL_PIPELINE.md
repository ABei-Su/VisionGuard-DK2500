# Pseudo Label Pipeline

This pipeline creates a pseudo-label dataset without manual annotation. It is useful for engineering iteration, but it does not replace high-quality human labels.

## 1. Capture

```bash
bash scripts/capture_v4_dataset.sh --scene indoor_lab --seconds 60 --fps-save 2
```

Output:

- `dataset/raw_v4/<session>/front`
- `dataset/raw_v4/<session>/left`
- `dataset/raw_v4/<session>/right`
- `dataset/raw_v4/<session>/lidar`

## 2. Auto Pseudo Label

```bash
.venv/bin/python scripts/auto_pseudo_label_dataset.py \
  --input dataset/raw_v4/<session> \
  --device NPU \
  --save-preview
```

Output:

- `dataset/pseudo_v4/<session>/labels`
- `dataset/pseudo_v4/<session>/pseudo_json`
- `dataset/pseudo_v4/<session>/preview`
- `pseudo_report.json`
- `pseudo_report.md`

## 3. Filter

```bash
.venv/bin/python scripts/filter_pseudo_labels.py \
  --input dataset/pseudo_v4/<session>
```

Filtering uses confidence, geometry, temporal consistency, tracker hits, and LiDAR-camera consistency.

## 4. Build YOLO Dataset

```bash
.venv/bin/python scripts/build_yolo_pseudo_dataset.py \
  --input dataset/pseudo_v4_filtered \
  --output dataset/yolo_pseudo_v4
```

This generates `data.yaml`, image folders, label folders, and a pseudo dataset report.

## 5. Training Stub

```bash
.venv/bin/python scripts/train_yolo_pseudo_stub.py
```

The script does not install dependencies and does not train by default.

## 6. Export Stub

```bash
.venv/bin/python scripts/export_openvino_model_stub.py --trained-model path/to/model.pt
```

If no trained model exists, it clearly reports that custom model export is not complete.

## Risks

- teacher errors propagate into pseudo labels
- blocked indoor classes can still appear in raw detections
- pseudo datasets require review before serious model claims
- custom classes not present in COCO are not learned automatically

