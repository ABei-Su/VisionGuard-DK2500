# RC1 NPU Benchmark Report

Current reported OpenVINO status:

- `available_devices`: CPU, NPU
- NPU status: READY
- Model: `models/yolov8n_openvino_model/yolov8n.xml`

Known benchmark result:

| Device | Avg latency | FPS |
| --- | ---: | ---: |
| CPU | approx 30.54 ms | approx 32.75 |
| NPU | approx 8.95 ms | approx 111.79 |

NPU speedup is approximately 3.4x faster than CPU for the current YOLOv8n OpenVINO IR baseline.

To refresh:

```bash
.venv/bin/python scripts/benchmark_openvino_devices.py --device CPU --iters 30
.venv/bin/python scripts/benchmark_openvino_devices.py --device NPU --iters 30
```

Conclusion: NPU deployment is completed for the current YOLOv8n OpenVINO IR baseline. This does not imply that a custom VisionGuard model has been trained.

