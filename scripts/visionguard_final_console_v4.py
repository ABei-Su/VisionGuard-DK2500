#!/usr/bin/env python3
"""VisionGuard Final Console V4: no-manual-label engineering pipeline entry."""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path
from typing import Any

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.perception.model_version import ModelVersion
from visionguard.ui.final_v4_theme import V4_COLORS as COLORS, STATUS_COLOR
from visionguard.ui.final_v4_widgets import put_text


def main() -> int:
    v3 = _load_v3()
    original_parser = v3._build_parser
    original_header = v3._draw_header

    def _build_parser_v4() -> argparse.ArgumentParser:
        parser = original_parser()
        parser.set_defaults(yolo_device="NPU", ui_mode="demo")
        parser.add_argument("--pseudo-label-preview", action="store_true")
        parser.add_argument("--model-stage", choices=("baseline", "pseudo", "custom"), default="baseline")
        parser.add_argument("--teacher-model", default="models/yolov8n_openvino_model/yolov8n.xml")
        parser.add_argument("--student-model", default="")
        parser.add_argument("--auto-device", dest="auto_device", action="store_true", default=True)
        parser.add_argument("--no-auto-device", dest="auto_device", action="store_false")
        return parser

    def _draw_header_v4(canvas: Any, risk: Any, yolo: Any, model_info: Any, args: argparse.Namespace, openvino_devices: list[str]) -> None:
        original_header(canvas, risk, yolo, model_info, args, openvino_devices)
        cv2.rectangle(canvas, (20, 10), (620, 88), COLORS["panel"], -1)
        color = STATUS_COLOR.get(risk.status, COLORS["unknown"])
        put_text(canvas, "VisionGuard Final Console V4", (32, 38), scale=0.92, color=COLORS["text"], thickness=2)
        put_text(canvas, "No-Manual-Label AI Pipeline", (34, 68), scale=0.56, color=COLORS["muted"])
        version = ModelVersion(stage=args.model_stage, teacher_model=args.teacher_model, student_model=args.student_model)
        npu_status = getattr(yolo, "final_npu_status", "NOT AVAILABLE")
        accel = "READY" if yolo.device == "NPU" and npu_status == "READY" else f"FALLBACK {yolo.device}" if yolo.device != "NPU" else npu_status
        details = [
            f"Model Stage: {version.display_name}",
            f"Pseudo Label: {'PREVIEW' if args.pseudo_label_preview else 'OFF'}",
            f"Custom Model: {'TRAINED' if version.custom_trained else 'NOT TRAINED'}",
            f"NPU Acceleration: {accel}",
        ]
        for idx, line in enumerate(details):
            put_text(canvas, line, (650 + (idx % 2) * 430, 34 + (idx // 2) * 30), scale=0.40, color=COLORS["npu"] if "NPU" in line else COLORS["text"])
        cv2.line(canvas, (20, 94), (canvas.shape[1] - 20, 94), color, 2, cv2.LINE_AA)

    v3._build_parser = _build_parser_v4
    v3._draw_header = _draw_header_v4
    return v3.main()


def _load_v3() -> Any:
    path = ROOT / "scripts" / "visionguard_final_console_v3.py"
    spec = importlib.util.spec_from_file_location("visionguard_final_console_v3_for_v4", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    raise SystemExit(main())

