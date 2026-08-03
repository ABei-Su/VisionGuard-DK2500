#!/usr/bin/env python3
"""VisionGuard Software Final RC2 INT8 console entry for COCO baseline NNCF PTQ."""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path
from typing import Any

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.ui.final_v4_theme import V4_COLORS as COLORS, STATUS_COLOR
from visionguard.ui.final_v4_widgets import put_text


def main() -> int:
    v3 = _load_v3()
    state: dict[str, Any] = {
        "model_precision": "FP",
        "int8_model_loaded": False,
        "int8_fallback": False,
        "selected_model_path": "",
        "int8_error": "",
    }
    original_parser = v3._build_parser
    original_header = v3._draw_header
    original_log_status = v3._log_status
    original_select_device = v3._select_openvino_device
    original_resolve_model = v3.resolve_model

    def _build_parser_rc2() -> argparse.ArgumentParser:
        parser = original_parser()
        parser.description = "VisionGuard Software Final RC2 INT8: NNCF PTQ model runtime for the COCO baseline teacher."
        parser.set_defaults(
            yolo_device="NPU",
            ui_mode="demo",
            record_path="data/demo_recordings/visionguard_rc2_int8_npu_demo.mp4",
            screenshot_path="data/demo_recordings/visionguard_rc2_int8_npu_demo.jpg",
            canvas_width=1920,
            canvas_height=1080,
            display_scale=0.65,
        )
        parser.add_argument("--int8-model", default="models/yolov8n_openvino_int8_rc2/yolov8n_int8.xml")
        parser.add_argument("--fp-model", default="models/yolov8n_openvino_model/yolov8n.xml")
        parser.add_argument("--prefer-int8", dest="prefer_int8", action="store_true", default=True)
        parser.add_argument("--no-prefer-int8", dest="prefer_int8", action="store_false")
        parser.add_argument("--allow-fp-fallback", dest="allow_fp_fallback", action="store_true", default=True)
        parser.add_argument("--no-fp-fallback", dest="allow_fp_fallback", action="store_false")
        parser.add_argument("--auto-device", dest="auto_device", action="store_true", default=True)
        parser.add_argument("--no-auto-device", dest="auto_device", action="store_false")
        parse_args = parser.parse_args

        def _parse_and_select(*args: Any, **kwargs: Any) -> argparse.Namespace:
            parsed = parse_args(*args, **kwargs)
            selected_model, precision, loaded, fallback, error = _select_model(parsed)
            if precision != "INT8" and not parsed.allow_fp_fallback and parsed.yolo_mode in {"real", "auto"}:
                parser.error(f"INT8 model unavailable and --no-fp-fallback set: {error}")
            parsed.yolo_model = selected_model
            state.update(
                {
                    "model_precision": precision,
                    "int8_model_loaded": loaded,
                    "int8_fallback": fallback,
                    "selected_model_path": selected_model,
                    "int8_error": error,
                }
            )
            return parsed

        parser.parse_args = _parse_and_select  # type: ignore[method-assign]
        return parser

    def _select_openvino_device_rc2(requested: str, prefer_npu: bool, available: list[str]) -> tuple[str, str]:
        if requested == "NPU":
            return ("NPU", "READY") if "NPU" in available else ("CPU", "FALLBACK_CPU")
        if requested == "AUTO":
            return ("NPU", "READY") if "NPU" in available else ("CPU", "FALLBACK_CPU")
        return original_select_device(requested, prefer_npu, available)

    def _resolve_model_rc2(model_arg: str | None, *, root: str | Path | None = None) -> Any:
        info = original_resolve_model(model_arg, root=root)
        path = Path(model_arg or "") if model_arg else None
        if path is not None and not path.is_absolute():
            path = Path(root or ROOT) / path
        if path and path.exists():
            desc = "COCO BASELINE INT8" if state["model_precision"] == "INT8" else "COCO BASELINE FP"
            labels = info.labels_path or _labels_for(path)
            return v3.ModelInfo(path, labels, "COCO_BASELINE", False, desc)
        return info

    def _draw_header_rc2(canvas: Any, risk: Any, yolo: Any, model_info: Any, args: argparse.Namespace, openvino_devices: list[str]) -> None:
        original_header(canvas, risk, yolo, model_info, args, openvino_devices)
        width = canvas.shape[1]
        color = STATUS_COLOR.get(risk.status, COLORS["unknown"])
        cv2.rectangle(canvas, (18, 8), (width - 18, 94), COLORS["panel"], -1)
        cv2.line(canvas, (18, 94), (width - 18, 94), color, 3, cv2.LINE_AA)
        put_text(canvas, "VisionGuard Software Final RC2 INT8", (32, 38), scale=0.95, color=COLORS["text"], thickness=2)
        put_text(canvas, "NNCF PTQ for COCO Baseline Teacher", (34, 70), scale=0.56, color=COLORS["muted"])
        npu_status = getattr(yolo, "final_npu_status", "NOT AVAILABLE")
        precision = state["model_precision"]
        precision_line = "INT8" if precision == "INT8" else "FP FALLBACK"
        items = [
            f"OpenVINO Device: {yolo.device}",
            f"NPU: {npu_status}",
            f"Model Precision: {precision_line}",
            "Model Stage: COCO BASELINE TEACHER",
            "Custom Model: NOT TRAINED",
            "Quantization: NNCF PTQ",
        ]
        for idx, line in enumerate(items):
            put_text(canvas, line, (620 + (idx % 3) * 360, 34 + (idx // 3) * 32), scale=0.48, color=COLORS["text"])
        if args.ui_mode in {"operator", "debug"}:
            summary = _benchmark_summary()
            put_text(canvas, summary, (620, 88), scale=0.38, color=COLORS["cyan"])
        cv2.rectangle(canvas, (1600, 14), (1890, 78), color, 2, cv2.LINE_AA)
        put_text(canvas, risk.status, (1622, 46), scale=0.92, color=color, thickness=2)
        put_text(canvas, f"SCORE {risk.score:02d}  ACTION {risk.action}", (1622, 68), scale=0.42, color=COLORS["text"])

    def _log_status_rc2(cameras: dict[str, Any], lidar_runtime: Any, lidar_state: Any, filter_results: dict[str, Any], tracks: dict[str, list[Any]], stable_tracks: dict[str, list[Any]], risk: Any, yolo: Any, model_info: Any) -> None:
        original_log_status(cameras, lidar_runtime, lidar_state, filter_results, tracks, stable_tracks, risk, yolo, model_info)
        v3.LOGGER.info(
            "rc2_model_precision=%s int8_model_loaded=%s int8_fallback=%s selected_model_path=%s int8_error=%s",
            state["model_precision"],
            state["int8_model_loaded"],
            state["int8_fallback"],
            state["selected_model_path"],
            state["int8_error"] or "none",
        )

    v3.WINDOW_NAME = "VisionGuard Software Final RC2 INT8"
    v3._build_parser = _build_parser_rc2
    v3._select_openvino_device = _select_openvino_device_rc2
    v3.resolve_model = _resolve_model_rc2
    v3._draw_header = _draw_header_rc2
    v3._log_status = _log_status_rc2
    return v3.main()


def _select_model(args: argparse.Namespace) -> tuple[str, str, bool, bool, str]:
    fp = _root(args.fp_model)
    int8 = _root(args.int8_model)
    requested_device = args.yolo_device
    if args.prefer_int8:
        ok, error = _compile_check(int8, requested_device)
        if ok:
            return str(int8), "INT8", True, False, ""
        if args.allow_fp_fallback:
            return str(fp), "FP", False, True, error
        return str(int8), "FP", False, False, error
    return str(fp), "FP", False, False, ""


def _compile_check(model_path: Path, requested_device: str) -> tuple[bool, str]:
    if not model_path.exists():
        return False, f"INT8 model not found: {model_path}"
    try:
        try:
            from openvino import Core
        except Exception:
            from openvino.runtime import Core
        core = Core()
        available = list(getattr(core, "available_devices", []))
        device = requested_device
        if device == "AUTO":
            device = "NPU" if "NPU" in available else "CPU"
        if device == "NPU" and "NPU" not in available:
            device = "CPU"
        model = core.read_model(str(model_path))
        compiled = core.compile_model(model, device)
        _ = compiled.input(0)
        return True, ""
    except Exception as exc:
        return False, str(exc).splitlines()[0][:300]


def _benchmark_summary() -> str:
    path = ROOT / "reports" / "rc2_fp_vs_int8_benchmark.json"
    if not path.exists():
        return "FP vs INT8 benchmark: report not found"
    try:
        import json

        data = json.loads(path.read_text(encoding="utf-8"))
        speed = data.get("speedups", {}).get("NPU_FP_vs_NPU_INT8")
        if speed is None:
            return "FP vs INT8 benchmark: see reports/rc2_fp_vs_int8_benchmark.md"
        return f"FP vs INT8 NPU speedup: {float(speed):.2f}x"
    except Exception:
        return "FP vs INT8 benchmark: report unreadable"


def _labels_for(path: Path) -> Path | None:
    for name in ("metadata.yaml", "labels.txt", "classes.txt", "coco.names"):
        candidate = path.parent / name
        if candidate.exists():
            return candidate
    return None


def _root(path_text: str) -> Path:
    path = Path(path_text)
    return path if path.is_absolute() else ROOT / path


def _load_v3() -> Any:
    path = ROOT / "scripts" / "visionguard_final_console_v3.py"
    spec = importlib.util.spec_from_file_location("visionguard_final_console_v3_for_rc2_int8", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    raise SystemExit(main())
