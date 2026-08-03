# NNCF INT8 Quantization Pipeline

NNCF post-training quantization can use representative calibration images. Detection labels are not required for calibration.

## Build Calibration Set

```bash
.venv/bin/python scripts/build_nncf_calibration_set.py \
  --input dataset/raw_v4 \
  --output dataset/calibration_v4 \
  --max-samples 300
```

The script samples front/left/right images and saves `calibration_manifest.json`.

## Quantize

```bash
.venv/bin/python scripts/quantize_openvino_nncf.py \
  --model models/yolov8n_openvino_model/yolov8n.xml \
  --calibration-dir dataset/calibration_v4 \
  --output models/yolov8n_openvino_int8_v4 \
  --max-samples 300
```

If `nncf` is not installed, the script prints:

```text
NNCF_NOT_INSTALLED
```

It does not install packages.

## Benchmark

After quantization, benchmark CPU/NPU with:

```bash
.venv/bin/python scripts/benchmark_openvino_devices.py --device CPU --iters 50
.venv/bin/python scripts/benchmark_openvino_devices.py --device NPU --iters 50
```

If NPU rejects an INT8 model, report it honestly.

