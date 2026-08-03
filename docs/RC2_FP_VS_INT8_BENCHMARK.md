# RC2 FP vs INT8 Benchmark

Available devices: CPU, NPU

OpenVINO version: `2024.6.0-17404-4c0f47d2335-releases/2024/6`

| Precision | Device | Status | Avg ms | P50 ms | P90 ms | FPS | Size MB |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| FP | CPU | OK | 30.53 | 29.85 | 31.62 | 32.76 | 12.34 |
| INT8 | CPU | OK | 13.56 | 12.92 | 14.86 | 73.75 | 3.58 |
| FP | NPU | OK | 9.03 | 8.99 | 9.36 | 110.78 | 12.34 |
| INT8 | NPU | OK | 8.16 | 7.81 | 8.91 | 122.59 | 3.58 |

Speedups:

- CPU FP vs CPU INT8: **2.25x**
- NPU FP vs NPU INT8: **1.11x**
- CPU FP vs NPU INT8: **3.74x**

INT8 is faster than FP on CPU and NPU in this run. NPU INT8 compile time is longer than FP, so demo startup may take longer.

Custom model trained: **NO**

Manual ground truth: **NO**
