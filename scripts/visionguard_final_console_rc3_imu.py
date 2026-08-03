#!/usr/bin/env python3
"""VisionGuard Software RC3: RC2 INT8 console plus ESP32-BNO080 IMU and voice USB probe."""
from __future__ import annotations

import argparse
import importlib.util
import sys
import time
from pathlib import Path
from typing import Any

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.fusion.imu_lidar_alignment import ImuLidarAlignment
from visionguard.imu.esp32_bno080_serial import Esp32Bno080SerialReader
from visionguard.imu.imu_calibration import load_zero_offset
from visionguard.imu.imu_filter import FilteredImuState, ImuOrientationFilter
from visionguard.voice.types import VoiceUsbStatus
from visionguard.voice.usb_voice_probe import probe_voice_usb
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
        "imu_reader": None,
        "imu_filter": None,
        "imu_alignment": ImuLidarAlignment(),
        "imu_filtered": FilteredImuState(status="OFF"),
        "motion_state": "UNKNOWN",
        "voice_status": VoiceUsbStatus(connected=False, protocol="off", note="voice probe disabled"),
    }
    original_parser = v3._build_parser
    original_header = v3._draw_header
    original_render = v3.render_final_console
    original_log_status = v3._log_status
    original_select_device = v3._select_openvino_device
    original_resolve_model = v3.resolve_model

    def _build_parser_rc3() -> argparse.ArgumentParser:
        parser = original_parser()
        parser.description = "VisionGuard Software RC3: NPU INT8 + ESP32-BNO080 IMU + USB voice probe."
        parser.set_defaults(
            yolo_device="NPU",
            ui_mode="demo",
            record_path="data/demo_recordings/visionguard_rc3_imu_npu_int8_demo.mp4",
            screenshot_path="data/demo_recordings/visionguard_rc3_imu_npu_int8_demo.jpg",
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
        parser.add_argument("--imu-enable", dest="imu_enable", action="store_true", default=True)
        parser.add_argument("--no-imu-enable", dest="imu_enable", action="store_false")
        parser.add_argument("--imu-port", default="auto")
        parser.add_argument("--imu-baud", type=int, default=115200)
        parser.add_argument("--imu-zero-on-start", action="store_true")
        parser.add_argument("--voice-probe", dest="voice_probe", action="store_true", default=True)
        parser.add_argument("--no-voice-probe", dest="voice_probe", action="store_false")
        parse_args = parser.parse_args

        def _parse_and_prepare(*args: Any, **kwargs: Any) -> argparse.Namespace:
            parsed = parse_args(*args, **kwargs)
            selected_model, precision, loaded, fallback, error = _select_model(parsed)
            if precision != "INT8" and not parsed.allow_fp_fallback and parsed.yolo_mode in {"real", "auto"}:
                parser.error(f"INT8 model unavailable and --no-fp-fallback set: {error}")
            parsed.yolo_model = selected_model
            state.update({"model_precision": precision, "int8_model_loaded": loaded, "int8_fallback": fallback, "selected_model_path": selected_model, "int8_error": error})
            if parsed.imu_enable:
                zero_offset = load_zero_offset()
                filt = ImuOrientationFilter(zero_offset=zero_offset)
                reader = Esp32Bno080SerialReader(parsed.imu_port, parsed.imu_baud, lidar_port=parsed.lidar_port)
                reader.start()
                if parsed.imu_zero_on_start:
                    reader.zero()
                state["imu_reader"] = reader
                state["imu_filter"] = filt
            else:
                state["imu_filtered"] = FilteredImuState(status="OFF")
            if parsed.voice_probe:
                try:
                    voice_status, voice_details = probe_voice_usb()
                    state["voice_status"] = voice_status
                    state["voice_details"] = voice_details
                except Exception as exc:
                    state["voice_status"] = VoiceUsbStatus(connected=False, protocol="unknown", note=f"voice probe failed: {exc}")
            else:
                state["voice_status"] = VoiceUsbStatus(connected=False, protocol="off", note="voice probe disabled")
            return parsed

        parser.parse_args = _parse_and_prepare  # type: ignore[method-assign]
        return parser

    def _select_openvino_device_rc3(requested: str, prefer_npu: bool, available: list[str]) -> tuple[str, str]:
        if requested == "NPU":
            return ("NPU", "READY") if "NPU" in available else ("CPU", "FALLBACK_CPU")
        if requested == "AUTO":
            return ("NPU", "READY") if "NPU" in available else ("CPU", "FALLBACK_CPU")
        return original_select_device(requested, prefer_npu, available)

    def _resolve_model_rc3(model_arg: str | None, *, root: str | Path | None = None) -> Any:
        info = original_resolve_model(model_arg, root=root)
        path = Path(model_arg or "") if model_arg else None
        if path is not None and not path.is_absolute():
            path = Path(root or ROOT) / path
        if path and path.exists():
            desc = "COCO BASELINE INT8" if state["model_precision"] == "INT8" else "COCO BASELINE FP"
            labels = info.labels_path or _labels_for(path)
            return v3.ModelInfo(path, labels, "COCO_BASELINE", False, desc)
        return info

    def _draw_header_rc3(canvas: Any, risk: Any, yolo: Any, model_info: Any, args: argparse.Namespace, openvino_devices: list[str]) -> None:
        original_header(canvas, risk, yolo, model_info, args, openvino_devices)
        width = canvas.shape[1]
        color = STATUS_COLOR.get(risk.status, COLORS["unknown"])
        imu_status = _imu_label(state)
        voice_status = _voice_label(state["voice_status"])
        cv2.rectangle(canvas, (18, 8), (width - 18, 94), COLORS["panel"], -1)
        cv2.line(canvas, (18, 94), (width - 18, 94), color, 3, cv2.LINE_AA)
        put_text(canvas, "VisionGuard Software RC3", (32, 38), scale=0.95, color=COLORS["text"], thickness=2)
        put_text(canvas, "Three-Cam + LiDAR + NPU INT8 + ESP32-BNO080 IMU", (34, 70), scale=0.54, color=COLORS["muted"])
        items = [
            f"OpenVINO Device: {yolo.device}",
            f"Model Precision: {state['model_precision']}",
            f"IMU: {imu_status}",
            f"Voice USB: {voice_status}",
            "Custom Model: NOT TRAINED",
            "Voice Protocol: UNKNOWN",
        ]
        for idx, line in enumerate(items):
            put_text(canvas, line, (620 + (idx % 3) * 360, 34 + (idx // 3) * 32), scale=0.48, color=COLORS["text"])
        cv2.rectangle(canvas, (1600, 14), (1890, 78), color, 2, cv2.LINE_AA)
        put_text(canvas, risk.status, (1622, 46), scale=0.92, color=color, thickness=2)
        put_text(canvas, f"SCORE {risk.score:02d}  ACTION {risk.action}", (1622, 68), scale=0.42, color=COLORS["text"])

    def _render_rc3(*args: Any, **kwargs: Any) -> Any:
        canvas = original_render(*args, **kwargs)
        parsed_args = args[13] if len(args) > 13 else None
        _refresh_imu_state(state, getattr(parsed_args, "angle_offset_deg", 0.0))
        _draw_imu_card(canvas, state)
        return canvas

    def _log_status_rc3(cameras: dict[str, Any], lidar_runtime: Any, lidar_state: Any, filter_results: dict[str, Any], tracks: dict[str, list[Any]], stable_tracks: dict[str, list[Any]], risk: Any, yolo: Any, model_info: Any) -> None:
        original_log_status(cameras, lidar_runtime, lidar_state, filter_results, tracks, stable_tracks, risk, yolo, model_info)
        _refresh_imu_state(state, 0.0)
        imu_reader = state.get("imu_reader")
        imu_status = imu_reader.get_status() if imu_reader else None
        imu = state.get("imu_filtered")
        voice = state.get("voice_status") or VoiceUsbStatus()
        v3.LOGGER.info(
            "rc3 imu_connected=%s imu_port=%s imu_fps=%.1f yaw_deg=%s pitch_deg=%s roll_deg=%s motion_state=%s voice_status=%s voice_protocol=%s model_precision=%s int8_loaded=%s int8_fallback=%s",
            bool(imu_status and imu_status.connected),
            imu_status.port if imu_status else "off",
            imu_status.fps if imu_status else 0.0,
            _fmt(getattr(imu, "yaw_deg", None)),
            _fmt(getattr(imu, "pitch_deg", None)),
            _fmt(getattr(imu, "roll_deg", None)),
            state.get("motion_state", "UNKNOWN"),
            _voice_label(voice),
            voice.protocol,
            state["model_precision"],
            state["int8_model_loaded"],
            state["int8_fallback"],
        )

    v3.WINDOW_NAME = "VisionGuard Software RC3 IMU"
    v3._build_parser = _build_parser_rc3
    v3._select_openvino_device = _select_openvino_device_rc3
    v3.resolve_model = _resolve_model_rc3
    v3._draw_header = _draw_header_rc3
    v3.render_final_console = _render_rc3
    v3._log_status = _log_status_rc3
    try:
        return v3.main()
    finally:
        reader = state.get("imu_reader")
        if reader is not None:
            reader.close()


def _select_model(args: argparse.Namespace) -> tuple[str, str, bool, bool, str]:
    fp = _root(args.fp_model)
    int8 = _root(args.int8_model)
    if args.prefer_int8:
        ok, error = _compile_check(int8, args.yolo_device)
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


def _refresh_imu_state(state: dict[str, Any], angle_offset_deg: float) -> None:
    reader = state.get("imu_reader")
    filt = state.get("imu_filter")
    if reader is None or filt is None:
        state["imu_filtered"] = FilteredImuState(status="OFF")
        state["motion_state"] = "UNKNOWN"
        return
    status = reader.get_status()
    filtered = filt.update(status.last_sample)
    alignment = state["imu_alignment"].update(filtered, angle_offset_deg)
    state["imu_filtered"] = filtered
    state["imu_status"] = status
    state["imu_alignment_state"] = alignment
    state["motion_state"] = alignment.motion_state


def _draw_imu_card(canvas: Any, state: dict[str, Any]) -> None:
    x, y, w, h = 1160, 642, 736, 150
    cv2.rectangle(canvas, (x, y), (x + w, y + h), COLORS["panel"], -1)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), COLORS["line"], 1, cv2.LINE_AA)
    imu = state.get("imu_filtered") or FilteredImuState(status="OFF")
    imu_status = state.get("imu_status")
    voice = state.get("voice_status") or VoiceUsbStatus()
    put_text(canvas, "ESP32-BNO080 IMU / VOICE USB", (x + 16, y + 30), scale=0.54, color=COLORS["text"], thickness=2)
    put_text(canvas, f"YAW {_fmt(imu.yaw_deg)}   PITCH {_fmt(imu.pitch_deg)}   ROLL {_fmt(imu.roll_deg)}", (x + 16, y + 62), scale=0.46, color=COLORS["cyan"])
    put_text(canvas, f"MOTION {state.get('motion_state','UNKNOWN')}   IMU FPS {(imu_status.fps if imu_status else 0.0):.1f}   PORT {(imu_status.port if imu_status else 'off')}", (x + 16, y + 92), scale=0.42, color=COLORS["text"])
    put_text(canvas, f"IMU {_imu_label(state)}   Voice USB {_voice_label(voice)}   Protocol {voice.protocol}", (x + 16, y + 122), scale=0.42, color=COLORS["muted"])


def _imu_label(state: dict[str, Any]) -> str:
    reader = state.get("imu_reader")
    if reader is None:
        return "OFF"
    status = reader.get_status()
    sample = status.last_sample
    if status.connected and sample and sample.status == "OK" and sample.yaw_deg is not None:
        return "OK"
    if status.error or status.samples == 0:
        return "LOST"
    return "PARTIAL"


def _voice_label(status: VoiceUsbStatus) -> str:
    if status.protocol == "off":
        return "OFF"
    return "DETECTED" if status.connected else "UNKNOWN"


def _fmt(value: Any) -> str:
    if value is None:
        return "n/a"
    try:
        return f"{float(value):.1f}"
    except Exception:
        return "n/a"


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
    spec = importlib.util.spec_from_file_location("visionguard_final_console_v3_for_rc3_imu", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    raise SystemExit(main())
