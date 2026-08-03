#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark OpenVINO devices for the VisionGuard YOLO model.")
    parser.add_argument("--model", default="models/yolov8n_openvino_model/yolov8n.xml")
    parser.add_argument("--image-size", type=int, default=640)
    parser.add_argument("--device", default="all", choices=("CPU", "GPU", "NPU", "AUTO", "all"))
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--iters", type=int, default=100)
    parser.add_argument("--output-json", default="reports/benchmark_openvino_devices.json")
    parser.add_argument("--output-md", default="reports/benchmark_openvino_devices.md")
    args = parser.parse_args()

    try:
        import openvino as ov
        try:
            from openvino import Core
        except Exception:
            from openvino.runtime import Core
    except Exception as exc:
        print(f"OpenVINO_IMPORT_FAILED={exc}")
        return 1

    model_path = Path(args.model)
    if not model_path.is_absolute():
        model_path = ROOT / model_path
    if not model_path.exists():
        print(f"MODEL_NOT_FOUND={model_path}")
        return 1

    core = Core()
    available = list(getattr(core, "available_devices", []))
    print(f"openvino_version={getattr(ov, '__version__', 'unknown')}")
    print("available_devices=" + (", ".join(available) if available else "none"))
    model = core.read_model(str(model_path))

    devices = _devices_to_benchmark(args.device, available)
    results: list[dict[str, Any]] = []
    for device in devices:
        result = _benchmark_device(core, model, device, args, available)
        results.append(result)
        if result["status"] == "OK":
            print(
                f"{device}: OK latency_avg_ms={result['avg_latency_ms']:.2f} "
                f"p50_ms={result['p50_latency_ms']:.2f} p90_ms={result['p90_latency_ms']:.2f} "
                f"fps={result['fps']:.2f} compile_ms={result['compile_time_ms']:.1f}"
            )
        else:
            print(f"{device}: {result['status']} {result.get('error', '')}")

    payload = {
        "model": str(model_path),
        "available_devices": available,
        "results": results,
    }
    output_json = _root_path(args.output_json)
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    output_md = _root_path(args.output_md)
    output_md.parent.mkdir(parents=True, exist_ok=True)
    output_md.write_text(_markdown_report(payload), encoding="utf-8")
    print(f"saved_json={output_json}")
    print(f"saved_md={output_md}")
    return 0


def _devices_to_benchmark(requested: str, available: list[str]) -> list[str]:
    if requested == "all":
        devices = [device for device in ("CPU", "GPU", "NPU") if device in available]
        if "AUTO" not in devices:
            devices.append("AUTO")
        if not devices:
            devices = ["CPU"]
        return devices
    return [requested]


def _benchmark_device(core: Any, model: Any, device: str, args: argparse.Namespace, available: list[str]) -> dict[str, Any]:
    if device != "AUTO" and device not in available:
        status = "NPU_NOT_AVAILABLE" if device == "NPU" else "NOT_AVAILABLE"
        return {"device": device, "status": status, "error": "not listed in Core().available_devices"}
    try:
        t0 = time.perf_counter()
        compiled = core.compile_model(model, device)
        compile_ms = (time.perf_counter() - t0) * 1000.0
        input_layer = compiled.input(0)
        shape = _input_shape(input_layer, args.image_size)
        tensor = np.random.rand(*shape).astype(np.float32)
        for _ in range(max(0, int(args.warmup))):
            _infer(compiled, tensor)
        latencies: list[float] = []
        for _ in range(max(1, int(args.iters))):
            start = time.perf_counter()
            _infer(compiled, tensor)
            latencies.append((time.perf_counter() - start) * 1000.0)
        avg = statistics.fmean(latencies)
        return {
            "device": device,
            "status": "OK",
            "compile_time_ms": compile_ms,
            "avg_latency_ms": avg,
            "p50_latency_ms": statistics.median(latencies),
            "p90_latency_ms": _percentile(latencies, 90),
            "fps": 1000.0 / avg if avg > 0 else 0.0,
            "iters": int(args.iters),
            "warmup": int(args.warmup),
            "input_shape": list(shape),
        }
    except Exception as exc:
        status = "NPU_COMPILE_FAILED" if device == "NPU" else "COMPILE_FAILED"
        return {"device": device, "status": status, "error": str(exc).splitlines()[0][:400]}


def _input_shape(input_layer: Any, image_size: int) -> tuple[int, ...]:
    try:
        shape = [int(dim) for dim in list(getattr(input_layer, "shape"))]
    except Exception:
        return (1, 3, image_size, image_size)
    if len(shape) != 4:
        return (1, 3, image_size, image_size)
    fixed = []
    for idx, dim in enumerate(shape):
        if dim > 0:
            fixed.append(dim)
        elif idx == 0:
            fixed.append(1)
        elif idx in (1, 3):
            fixed.append(3 if idx == 1 else image_size)
        else:
            fixed.append(image_size)
    return tuple(fixed)


def _infer(compiled: Any, tensor: np.ndarray) -> None:
    try:
        compiled([tensor])
    except TypeError:
        compiled.infer_new_request({0: tensor})


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return ordered[idx]


def _root_path(path_text: str) -> Path:
    path = Path(path_text)
    return path if path.is_absolute() else ROOT / path


def _markdown_report(payload: dict[str, Any]) -> str:
    lines = [
        "# OpenVINO Device Benchmark",
        "",
        f"Model: `{payload['model']}`",
        "",
        "Available devices: " + (", ".join(payload["available_devices"]) if payload["available_devices"] else "none"),
        "",
        "| Device | Status | Avg ms | P50 ms | P90 ms | FPS | Compile ms |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in payload["results"]:
        if row.get("status") == "OK":
            lines.append(
                f"| {row['device']} | OK | {row['avg_latency_ms']:.2f} | {row['p50_latency_ms']:.2f} | "
                f"{row['p90_latency_ms']:.2f} | {row['fps']:.2f} | {row['compile_time_ms']:.1f} |"
            )
        else:
            lines.append(f"| {row['device']} | {row.get('status')} | - | - | - | - | - |")
    lines.append("")
    if "NPU" not in payload["available_devices"]:
        lines.append("NPU_NOT_AVAILABLE: OpenVINO did not list NPU in `Core().available_devices`.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())

