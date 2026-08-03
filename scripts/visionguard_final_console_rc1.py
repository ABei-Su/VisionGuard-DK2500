#!/usr/bin/env python3
"""VisionGuard Software Final RC1 console entry.

This file is intentionally a thin release-candidate wrapper around the
already-validated Final Console V3 runtime.  It changes presentation,
defaults, NPU fallback wording, and RC1 metrics export without touching V3/V4.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path
from typing import Any

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.ui.final_v4_theme import V4_COLORS as COLORS, STATUS_COLOR
from visionguard.ui.final_v4_widgets import put_text


def main() -> int:
    v3 = _load_v3()
    state: dict[str, Any] = {"args": None, "metrics_jsonl": None, "recorder": {"active": False, "frames": 0}}

    original_parser = v3._build_parser
    original_header = v3._draw_header
    original_log_status = v3._log_status
    original_select_device = v3._select_openvino_device
    original_render = v3.render_final_console

    def _build_parser_rc1() -> argparse.ArgumentParser:
        parser = original_parser()
        parser.description = "VisionGuard Software Final RC1: three-cam + LiDAR + OpenVINO NPU release candidate."
        parser.set_defaults(
            yolo_device="NPU",
            ui_mode="demo",
            record_path="data/demo_recordings/visionguard_rc1_npu_demo.mp4",
            screenshot_path="data/demo_recordings/visionguard_rc1_npu_demo.jpg",
            canvas_width=1920,
            canvas_height=1080,
            display_scale=0.65,
        )
        parser.add_argument("--release-mode", default="rc1", choices=("rc1",))
        parser.add_argument("--show-model-stage", action="store_true")
        parser.add_argument("--show-npu-benchmark", action="store_true")
        parser.add_argument("--show-pseudo-status", action="store_true")
        parser.add_argument("--show-limitations", action="store_true")
        parser.add_argument("--auto-device", dest="auto_device", action="store_true", default=True)
        parser.add_argument("--no-auto-device", dest="auto_device", action="store_false")
        parser.add_argument("--save-metrics-json", default="reports/rc1_live_metrics.json")
        parse_args = parser.parse_args

        def _parse_and_prepare(*args: Any, **kwargs: Any) -> argparse.Namespace:
            parsed = parse_args(*args, **kwargs)
            state["args"] = parsed
            metrics_path = _root_path(parsed.save_metrics_json)
            metrics_path.parent.mkdir(parents=True, exist_ok=True)
            jsonl_path = metrics_path.with_suffix(".jsonl")
            state["metrics_json"] = metrics_path
            state["metrics_jsonl"] = jsonl_path
            jsonl_path.write_text("", encoding="utf-8")
            metrics_path.write_text(
                json.dumps(
                    {
                        "release": "rc1",
                        "model_stage": "COCO BASELINE TEACHER",
                        "custom_model_trained": False,
                        "pseudo_pipeline_ready": True,
                        "metrics_jsonl": str(jsonl_path),
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            return parsed

        parser.parse_args = _parse_and_prepare  # type: ignore[method-assign]
        return parser

    def _select_openvino_device_rc1(requested: str, prefer_npu: bool, available: list[str]) -> tuple[str, str]:
        args = state.get("args")
        npu_ready = "NPU" in available
        auto_device = bool(getattr(args, "auto_device", True))
        if requested == "NPU":
            if npu_ready:
                return "NPU", "READY"
            return "CPU", "FALLBACK_CPU"
        if requested == "AUTO":
            if auto_device and npu_ready:
                return "NPU", "READY"
            return "CPU", "FALLBACK_CPU" if auto_device else ("NOT SELECTED" if npu_ready else "NOT AVAILABLE")
        return original_select_device(requested, prefer_npu, available)

    def _draw_header_rc1(canvas: Any, risk: Any, yolo: Any, model_info: Any, args: argparse.Namespace, openvino_devices: list[str]) -> None:
        original_header(canvas, risk, yolo, model_info, args, openvino_devices)
        width = canvas.shape[1]
        color = STATUS_COLOR.get(risk.status, COLORS["unknown"])
        cv2.rectangle(canvas, (18, 8), (width - 18, 94), COLORS["panel"], -1)
        cv2.line(canvas, (18, 94), (width - 18, 94), color, 3, cv2.LINE_AA)
        put_text(canvas, "VisionGuard Software Final RC1", (32, 38), scale=0.95, color=COLORS["text"], thickness=2)
        put_text(canvas, "Three-Cam + LiDAR + OpenVINO NPU", (34, 70), scale=0.56, color=COLORS["muted"])
        npu_status = getattr(yolo, "final_npu_status", "NOT AVAILABLE")
        npu_label = "READY" if npu_status == "READY" else "FALLBACK"
        items = [
            "Hardware: 3CAM + LiDAR",
            f"OpenVINO Device: {yolo.device}",
            f"NPU: {npu_label if yolo.device != 'NPU' else npu_status}",
            "Model: COCO BASELINE TEACHER",
            "Custom Model: NOT TRAINED",
            "Training: PSEUDO PIPELINE READY",
        ]
        x0 = 620
        for idx, line in enumerate(items):
            put_text(canvas, line, (x0 + (idx % 3) * 360, 34 + (idx // 3) * 32), scale=0.48, color=COLORS["text"])
        if args.show_limitations or args.ui_mode in {"operator", "debug"}:
            put_text(canvas, "Limits: pseudo labels are not ground truth | custom model NOT YET", (620, 88), scale=0.38, color=COLORS["warn"])
        cv2.rectangle(canvas, (1600, 14), (1890, 78), color, 2, cv2.LINE_AA)
        put_text(canvas, risk.status, (1622, 46), scale=0.92, color=color, thickness=2)
        put_text(canvas, f"SCORE {risk.score:02d}  ACTION {risk.action}", (1622, 68), scale=0.42, color=COLORS["text"])

    def _render_rc1(*args: Any, **kwargs: Any) -> Any:
        canvas = original_render(*args, **kwargs)
        if len(args) >= 12:
            recorder = args[11]
            state["recorder"] = {"active": bool(getattr(recorder, "active", False)), "frames": int(getattr(recorder, "frames", 0))}
        return canvas

    def _log_status_rc1(cameras: dict[str, Any], lidar_runtime: Any, lidar_state: Any, filter_results: dict[str, Any], tracks: dict[str, list[Any]], stable_tracks: dict[str, list[Any]], risk: Any, yolo: Any, model_info: Any) -> None:
        original_log_status(cameras, lidar_runtime, lidar_state, filter_results, tracks, stable_tracks, risk, yolo, model_info)
        metrics_path = state.get("metrics_jsonl")
        if metrics_path is None:
            return
        recorder = state.get("recorder") or {}
        row = {
            "timestamp": time.time(),
            "status": risk.status,
            "score": int(risk.score),
            "action": risk.action,
            "reason": risk.reason,
            "front_fps": float(cameras["front"].fps),
            "left_fps": float(cameras["left"].fps),
            "right_fps": float(cameras["right"].fps),
            "yolo_fps": float(getattr(yolo, "fps", 0.0)),
            "selected_device": getattr(yolo, "device", "unknown"),
            "npu_status": getattr(yolo, "final_npu_status", "NOT AVAILABLE"),
            "front_det": len(filter_results["front"].accepted),
            "left_det": len(filter_results["left"].accepted),
            "right_det": len(filter_results["right"].accepted),
            "stable_tracks": sum(len(v) for v in stable_tracks.values()),
            "filtered_classes": v3._blocked_summary(filter_results),
            "nearest_mm": _number(getattr(lidar_state, "nearest_mm", None)),
            "front_mm": _number(getattr(lidar_state, "front_mm", None)),
            "left_mm": _number(getattr(lidar_state, "left_mm", None)),
            "right_mm": _number(getattr(lidar_state, "right_mm", None)),
            "back_mm": _number(getattr(lidar_state, "back_mm", None)),
            "ttc_summary": getattr(risk, "ttc_summary", "none"),
            "lidar_packets": int(getattr(lidar_runtime, "packets_window", 0)),
            "lidar_points": int(getattr(lidar_runtime, "points_window", 0)),
            "recording": bool(recorder.get("active", False)),
            "record_frames": int(recorder.get("frames", 0)),
            "model_stage": "COCO BASELINE TEACHER",
            "custom_model_trained": False,
            "pseudo_stage": "PSEUDO PIPELINE READY",
        }
        with Path(metrics_path).open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        latest = state.get("metrics_json")
        if latest is not None:
            Path(latest).write_text(json.dumps(row, indent=2, ensure_ascii=False), encoding="utf-8")

    v3.WINDOW_NAME = "VisionGuard Software Final RC1"
    v3._build_parser = _build_parser_rc1
    v3._select_openvino_device = _select_openvino_device_rc1
    v3._draw_header = _draw_header_rc1
    v3.render_final_console = _render_rc1
    v3._log_status = _log_status_rc1
    return v3.main()


def _root_path(path_text: str) -> Path:
    path = Path(path_text)
    return path if path.is_absolute() else ROOT / path


def _number(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return round(float(value), 2)
    except Exception:
        return None


def _load_v3() -> Any:
    path = ROOT / "scripts" / "visionguard_final_console_v3.py"
    spec = importlib.util.spec_from_file_location("visionguard_final_console_v3_for_rc1", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    raise SystemExit(main())
