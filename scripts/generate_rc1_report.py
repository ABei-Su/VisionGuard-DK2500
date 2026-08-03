#!/usr/bin/env python3
"""Generate the Intel Cup oriented RC1 final summary document."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.rc1.metrics import read_json
from visionguard.rc1.reporting import write_markdown


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate RC1 final summary for presentation material.")
    parser.add_argument("--metrics", default="reports/rc1_metrics_summary.json")
    parser.add_argument("--output", default="docs/RC1_FINAL_SUMMARY_FOR_INTEL_CUP.md")
    args = parser.parse_args()
    metrics = read_json(args.metrics, {})
    cpu = metrics.get("cpu_benchmark") or {}
    npu = metrics.get("npu_benchmark") or {}
    speedup = metrics.get("npu_speedup")
    speedup_text = "n/a" if speedup is None else f"{float(speedup):.2f}x"
    write_markdown(
        args.output,
        "VisionGuard Software Final RC1 Summary For Intel Cup",
        [
            ("Project Goal", "VisionGuard is an omni-directional AI situation-awareness helmet prototype for riding safety."),
            ("Completed RC1 Scope", "Three USB cameras, T-mini Plus LiDAR, OpenVINO YOLO, NPU deployment, safety class filtering, tracking, TTC, LiDAR fusion, final console UI, recording, and no-manual-label data pipeline are integrated in software."),
            ("Hardware", "front_main=/dev/video0, rear_left=/dev/video2, rear_right=/dev/video4, T-mini Plus LiDAR=/dev/ttyUSB0 @ 230400."),
            ("OpenVINO NPU", f"Available devices: {', '.join(metrics.get('openvino_devices', [])) or 'unknown'}.\n\nCPU avg latency={cpu.get('avg_latency_ms', 'n/a')} ms, FPS={cpu.get('fps', 'n/a')}.\n\nNPU avg latency={npu.get('avg_latency_ms', 'n/a')} ms, FPS={npu.get('fps', 'n/a')}.\n\nNPU speedup={speedup_text}."),
            ("Algorithm", "Current model: COCO BASELINE TEACHER. RC1 adds riding safety class filtering, blocked-class suppression, per-camera tracking, sector LiDAR fusion, TTC trend estimation, and decision-level risk output."),
            ("UI And Recording", "RC1 supports GUI, headless operation, final canvas recording, screenshot saving, live JSONL metrics, and release packaging."),
            ("Data Pipeline", "No-manual-label pipeline is ready: raw capture, pseudo labeling, quality filtering, YOLO pseudo dataset export, calibration set generation, replay, and no-label evaluation."),
            ("NNCF Status", "NNCF INT8 quantization pipeline is prepared. Execution is pending `nncf` installation unless the current environment already provides it."),
            ("Truthful Boundaries", "Custom VisionGuard model: NOT YET.\n\nManual ground truth: NOT YET.\n\nPrecision/recall/mAP: NOT AVAILABLE without labels.\n\nPseudo labels are not ground truth."),
            ("Next Stage", "Collect real riding scenes, review a small pseudo-label subset manually, train a custom model on a GPU PC, export OpenVINO IR, run NNCF INT8 PTQ, and later add physical alert hardware only after independent bring-up."),
            ("Conclusion", "Current four-hardware software demo can be considered Software Final RC1 ready. Dedicated custom model training is not complete."),
        ],
    )
    print(f"RC1_FINAL_SUMMARY={ROOT / args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
