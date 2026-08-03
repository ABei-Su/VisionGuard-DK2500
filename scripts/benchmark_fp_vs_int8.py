#!/usr/bin/env python3
"""Benchmark FP OpenVINO IR against RC2 INT8 OpenVINO IR on CPU/NPU/AUTO."""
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark FP vs INT8 OpenVINO YOLO models.")
    parser.add_argument("--fp-model", default="models/yolov8n_openvino_model/yolov8n.xml")
    parser.add_argument("--int8-model", default="models/yolov8n_openvino_int8_rc2/yolov8n_int8.xml")
    parser.add_argument("--device", choices=("CPU", "NPU", "AUTO", "all"), default="all")
    parser.add_argument("--iters", type=int, default=100)
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--image-size", type=int, default=640)
    parser.add_argument("--output-json", default="reports/rc2_fp_vs_int8_benchmark.json")
    parser.add_argument("--output-md", default="reports/rc2_fp_vs_int8_benchmark.md")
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

    core = Core()
    available = list(getattr(core, "available_devices", []))
    devices = _devices(args.device, available)
    models = [("FP", _root(args.fp_model)), ("INT8", _root(args.int8_model))]
    rows: list[dict[str, Any]] = []
    for precision, model_path in models:
        for device in devices:
            row = _bench(core, precision, model_path, device, args, available)
            rows.append(row)
            if row["status"] == "OK":
                print(f"{precision} {device}: OK avg_ms={row['avg_latency_ms']:.2f} fps={row['fps']:.2f} compile_ms={row['compile_ms']:.1f}")
            else:
                print(f"{precision} {device}: {row['status']} {row.get('error', '')}")
    payload = {
        "available_devices": available,
        "openvino_version": getattr(ov, "__version__", "unknown"),
        "fp_model": str(_root(args.fp_model)),
        "int8_model": str(_root(args.int8_model)),
        "results": rows,
        "speedups": _speedups(rows),
        "custom_model_trained": "NO",
        "manual_ground_truth": "NO",
        "int8_target": "COCO baseline OpenVINO IR",
    }
    _write(args, payload)
    print(f"BENCHMARK_JSON={_root(args.output_json)}")
    return 0 if any(row["status"] == "OK" for row in rows) else 1


def _root(path_text: str) -> Path:
    path = Path(path_text)
    return path if path.is_absolute() else ROOT / path


def _devices(requested: str, available: list[str]) -> list[str]:
    if requested == "all":
        result = [device for device in ("CPU", "NPU") if device in available]
        result.append("AUTO")
        return result
    return [requested]


def _bench(core: Any, precision: str, model_path: Path, device: str, args: argparse.Namespace, available: list[str]) -> dict[str, Any]:
    row: dict[str, Any] = {
        "precision": precision,
        "model": str(model_path),
        "device": device,
        "model_size_mb": _model_size_mb(model_path),
    }
    if not model_path.exists():
        row.update(status="MODEL_NOT_FOUND", error=str(model_path))
        return row
    if device != "AUTO" and device not in available:
        row.update(status="NPU_NOT_AVAILABLE" if device == "NPU" else "NOT_AVAILABLE", error="device not in Core().available_devices")
        return row
    try:
        model = core.read_model(str(model_path))
        start = time.perf_counter()
        compiled = core.compile_model(model, device)
        compile_ms = (time.perf_counter() - start) * 1000.0
        shape = _input_shape(compiled.input(0), args.image_size)
        tensor = np.random.rand(*shape).astype(np.float32)
        for _ in range(max(0, args.warmup)):
            _infer(compiled, tensor)
        latencies = []
        for _ in range(max(1, args.iters)):
            t0 = time.perf_counter()
            _infer(compiled, tensor)
            latencies.append((time.perf_counter() - t0) * 1000.0)
        avg = statistics.fmean(latencies)
        row.update(
            status="OK",
            compile_ms=compile_ms,
            avg_latency_ms=avg,
            p50_ms=statistics.median(latencies),
            p90_ms=_percentile(latencies, 90),
            fps=1000.0 / avg if avg > 0 else 0.0,
            iters=args.iters,
            warmup=args.warmup,
            input_shape=list(shape),
        )
    except Exception as exc:
        row.update(status="INT8_NPU_COMPILE_FAILED" if precision == "INT8" and device == "NPU" else "COMPILE_FAILED", error=str(exc).splitlines()[0][:500])
    return row


def _input_shape(input_layer: Any, image_size: int) -> tuple[int, ...]:
    try:
        shape = [int(dim) for dim in list(getattr(input_layer, "shape"))]
    except Exception:
        return (1, 3, image_size, image_size)
    if len(shape) != 4:
        return (1, 3, image_size, image_size)
    return tuple(dim if dim > 0 else (1 if idx == 0 else image_size) for idx, dim in enumerate(shape))


def _infer(compiled: Any, tensor: np.ndarray) -> None:
    try:
        compiled([tensor])
    except TypeError:
        compiled.infer_new_request({0: tensor})


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return ordered[idx]


def _model_size_mb(xml_path: Path) -> float:
    size = xml_path.stat().st_size if xml_path.exists() else 0
    bin_path = xml_path.with_suffix(".bin")
    if bin_path.exists():
        size += bin_path.stat().st_size
    return size / (1024.0 * 1024.0)


def _speedups(rows: list[dict[str, Any]]) -> dict[str, float | None]:
    def fps(precision: str, device: str) -> float | None:
        for row in rows:
            if row.get("precision") == precision and row.get("device") == device and row.get("status") == "OK":
                return float(row.get("fps", 0.0))
        return None
    cpu_fp, cpu_int8 = fps("FP", "CPU"), fps("INT8", "CPU")
    npu_fp, npu_int8 = fps("FP", "NPU"), fps("INT8", "NPU")
    return {
        "CPU_FP_vs_CPU_INT8": _ratio(cpu_int8, cpu_fp),
        "NPU_FP_vs_NPU_INT8": _ratio(npu_int8, npu_fp),
        "CPU_FP_vs_NPU_INT8": _ratio(npu_int8, cpu_fp),
    }


def _ratio(new: float | None, old: float | None) -> float | None:
    if new is None or old is None or old <= 0:
        return None
    return new / old


def _write(args: argparse.Namespace, payload: dict[str, Any]) -> None:
    json_path = _root(args.output_json)
    md_path = _root(args.output_md)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path.write_text(_markdown(payload), encoding="utf-8")


def _markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# RC2 FP vs INT8 Benchmark",
        "",
        f"Available devices: {', '.join(payload.get('available_devices', [])) or 'none'}",
        "",
        "| Precision | Device | Status | Avg ms | P50 ms | P90 ms | FPS | Size MB |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in payload["results"]:
        lines.append(
            f"| {row['precision']} | {row['device']} | {row['status']} | {_fmt(row.get('avg_latency_ms'))} | "
            f"{_fmt(row.get('p50_ms'))} | {_fmt(row.get('p90_ms'))} | {_fmt(row.get('fps'))} | {_fmt(row.get('model_size_mb'))} |"
        )
    lines.extend(["", "## Speedups", ""])
    for key, value in payload["speedups"].items():
        lines.append(f"- {key}: {_fmt(value)}x")
    lines.extend(["", "Custom model trained: **NO**", "", "Manual ground truth: **NO**", "", "INT8 target: **COCO baseline OpenVINO IR**"])
    return "\n".join(lines) + "\n"


def _fmt(value: Any) -> str:
    return "-" if value is None else f"{float(value):.2f}"


if __name__ == "__main__":
    raise SystemExit(main())
