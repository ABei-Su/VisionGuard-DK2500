#!/usr/bin/env python3
"""Collect RC1 benchmark, runtime, dataset, pseudo-label, and recording metrics."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.rc1.metrics import average, benchmark_device, read_json, read_jsonl
from visionguard.rc1.reporting import write_json, write_markdown


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect VisionGuard RC1 metrics into one summary.")
    parser.add_argument("--output-json", default="reports/rc1_metrics_summary.json")
    parser.add_argument("--output-md", default="reports/rc1_metrics_summary.md")
    args = parser.parse_args()

    benchmark_payloads = [
        read_json("reports/benchmark_openvino_cpu.json", {}),
        read_json("reports/benchmark_openvino_npu.json", {}),
        read_json("reports/benchmark_openvino_devices.json", {}),
    ]
    cpu = benchmark_device(benchmark_payloads, "CPU")
    npu = benchmark_device(benchmark_payloads, "NPU")
    live_rows = read_jsonl("reports/rc1_live_metrics.jsonl")
    dataset = read_json("reports/dataset_v4_validation.json", {})
    pseudo = read_json("reports/pseudo_label_validation.json", {})
    recording = read_json("reports/recording_validation.json", {})
    no_label = read_json("reports/v4_no_label_eval.json", {})
    devices = _devices(benchmark_payloads)
    speedup = None
    if cpu and npu and cpu.get("fps") and npu.get("fps"):
        speedup = float(npu["fps"]) / max(1e-9, float(cpu["fps"]))
    payload: dict[str, Any] = {
        "openvino_devices": devices,
        "cpu_benchmark": cpu,
        "npu_benchmark": npu,
        "npu_speedup": speedup,
        "camera_fps": {
            "front": average(live_rows, "front_fps"),
            "left": average(live_rows, "left_fps"),
            "right": average(live_rows, "right_fps"),
        },
        "yolo_fps": average(live_rows, "yolo_fps"),
        "lidar_packets_per_sec": average(live_rows, "lidar_packets"),
        "lidar_points_per_sec": average(live_rows, "lidar_points"),
        "latest_status": live_rows[-1] if live_rows else {},
        "dataset_sessions": dataset.get("session_count", 0),
        "pseudo_labels": pseudo.get("pseudo", {}),
        "recording_files": recording.get("file_count", 0),
        "no_label_eval": no_label,
        "custom_training_status": "NO",
        "current_model": "COCO BASELINE TEACHER",
        "known_limitations": [
            "Custom VisionGuard model is not trained yet.",
            "Pseudo labels are not manual ground truth.",
            "No-label evaluation cannot provide precision/recall.",
            "NNCF INT8 execution requires nncf in the environment.",
        ],
    }
    write_json(args.output_json, payload)
    write_markdown(
        args.output_md,
        "RC1 Metrics Summary",
        [
            ("OpenVINO", f"Devices: {', '.join(devices) if devices else 'unknown'}\n\nNPU speedup: {_fmt(speedup)}x"),
            ("Benchmarks", _bench_text(cpu, npu)),
            ("Live Runtime", _runtime_text(payload)),
            ("Data Pipeline", f"Dataset sessions: {payload['dataset_sessions']}\n\nPseudo labels: {payload['pseudo_labels']}"),
            ("Recordings", f"Recording files: {payload['recording_files']}"),
            ("Limitations", "\n".join(f"- {item}" for item in payload["known_limitations"])),
        ],
    )
    print(f"RC1_METRICS_JSON={ROOT / args.output_json}")
    print(f"NPU_SPEEDUP={_fmt(speedup)}")
    return 0


def _devices(payloads: list[dict[str, Any]]) -> list[str]:
    for payload in payloads:
        devices = payload.get("available_devices") if isinstance(payload, dict) else None
        if devices:
            return list(devices)
    return []


def _fmt(value: Any) -> str:
    return "n/a" if value is None else f"{float(value):.2f}"


def _bench_text(cpu: dict[str, Any] | None, npu: dict[str, Any] | None) -> str:
    lines = ["| Device | Status | Avg ms | FPS |", "| --- | --- | ---: | ---: |"]
    for name, row in (("CPU", cpu), ("NPU", npu)):
        if row:
            lines.append(f"| {name} | {row.get('status')} | {_fmt(row.get('avg_latency_ms'))} | {_fmt(row.get('fps'))} |")
        else:
            lines.append(f"| {name} | missing | - | - |")
    return "\n".join(lines)


def _runtime_text(payload: dict[str, Any]) -> str:
    fps = payload["camera_fps"]
    return (
        f"Camera FPS avg: front={_fmt(fps['front'])}, left={_fmt(fps['left'])}, right={_fmt(fps['right'])}\n\n"
        f"YOLO FPS avg: {_fmt(payload['yolo_fps'])}\n\n"
        f"LiDAR packets/s avg: {_fmt(payload['lidar_packets_per_sec'])}, points/s avg: {_fmt(payload['lidar_points_per_sec'])}"
    )


if __name__ == "__main__":
    raise SystemExit(main())

