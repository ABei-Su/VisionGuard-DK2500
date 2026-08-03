# NPU Deployment And Benchmark

This document describes how VisionGuard checks OpenVINO CPU/GPU/NPU readiness. It is intentionally conservative: if OpenVINO does not list `NPU`, VisionGuard reports `NPU_NOT_AVAILABLE` and continues on CPU.

## Probe Devices

```bash
.venv/bin/python scripts/probe_openvino_devices.py
```

The probe prints:

- OpenVINO version
- `Core().available_devices`
- compile result for `CPU`, `GPU`, `NPU`, and `AUTO`
- Linux system hints such as `/dev/accel*` and `/dev/dri/renderD*`
- `NPU_READY`, `NPU_COMPILE_FAILED`, or `NPU_NOT_VISIBLE_TO_OPENVINO`

If `available_devices` only shows `CPU`, the NPU is not visible to OpenVINO. In that case do not claim NPU deployment.

## Benchmark

CPU benchmark:

```bash
.venv/bin/python scripts/benchmark_openvino_devices.py \
  --device CPU \
  --iters 50
```

NPU benchmark, only if probe shows NPU:

```bash
.venv/bin/python scripts/benchmark_openvino_devices.py \
  --device NPU \
  --iters 50
```

If NPU is not listed, the benchmark prints `NPU_NOT_AVAILABLE` and does not fail the whole workflow.

Reports are saved to:

- `reports/benchmark_openvino_devices.json`
- `reports/benchmark_openvino_devices.md`

## Final Console Device Logic

Default:

```bash
--yolo-device CPU
```

Optional:

```bash
--yolo-device AUTO --prefer-npu
```

Selection rule:

- if `--prefer-npu` is set and OpenVINO reports `NPU`, V3 selects NPU
- otherwise V3 uses CPU
- if NPU is requested but unavailable, V3 falls back to CPU and displays `NPU: NOT AVAILABLE`

The UI always displays:

- `OpenVINO Device: CPU/GPU/NPU`
- `NPU: READY / NOT AVAILABLE / NOT SELECTED`
- `Model: COCO BASELINE / CUSTOM MODEL`

## Current Expected State

Current logs show OpenVINO available devices as `CPU` only. That means:

- current real inference device is CPU
- NPU is not yet validated
- NPU benchmark should report `NPU_NOT_AVAILABLE`

