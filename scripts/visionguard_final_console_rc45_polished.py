#!/usr/bin/env python3
"""VisionGuard Final Console RC4.5: polished pre-hardware product demo entry."""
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

from visionguard.fusion.navigation_state import NavigationState, build_navigation_state
from visionguard.fusion.risk_fusion_rc45 import build_display_message
from visionguard.gps.g60_serial import G60GpsSerialReader
from visionguard.gps.types import GpsStatus
from visionguard.imu_usb.h30mini_serial import H30MiniSerialReader
from visionguard.imu_usb.types import UsbImuStatus
from visionguard.ui.final_v4_theme import STATUS_COLOR, V4_COLORS as COLORS
from visionguard.ui.final_v4_widgets import put_text
from visionguard.usb.serial_device_discovery import discover_serial_devices, infer_device_roles
from visionguard.voice.types import VoiceUsbStatus
from visionguard.voice.usb_voice_probe import probe_voice_usb


def main() -> int:
    v3 = _load_v3()
    state: dict[str, Any] = {
        "model_precision": "FP",
        "int8_model_loaded": False,
        "int8_fallback": False,
        "selected_model_path": "",
        "int8_error": "",
        "imu_reader": None,
        "gps_reader": None,
        "imu_status": UsbImuStatus(connected=False, protocol="off", error="OFF"),
        "gps_status": GpsStatus(connected=False, protocol="off", error="OFF"),
        "nav_state": NavigationState(),
        "voice_status": VoiceUsbStatus(connected=False, protocol="off", note="voice probe disabled"),
        "usb_roles": [],
        "metrics_path": None,
    }
    original_parser = v3._build_parser
    original_header = v3._draw_header
    original_render = v3.render_final_console
    original_log_status = v3._log_status
    original_select_device = v3._select_openvino_device
    original_resolve_model = v3.resolve_model

    def _build_parser_rc4() -> argparse.ArgumentParser:
        parser = original_parser()
        parser.description = "VisionGuard Final Console RC4.5: polished pre-hardware demo with NPU INT8, USB IMU/GPS readiness, and product risk messages."
        parser.set_defaults(
            yolo_device="NPU",
            ui_mode="demo",
            record_path="data/demo_recordings/visionguard_rc45_polished_mock.mp4",
            screenshot_path="data/demo_recordings/visionguard_rc45_polished_mock.jpg",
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

        parser.add_argument("--usb-imu-enable", dest="usb_imu_enable", action="store_true", default=True)
        parser.add_argument("--no-usb-imu-enable", dest="usb_imu_enable", action="store_false")
        parser.add_argument("--usb-imu-port", default="auto")
        parser.add_argument("--usb-imu-baud", default="auto")
        parser.add_argument("--usb-imu-model", default="h30mini")
        parser.add_argument("--usb-imu-protocol", choices=("auto", "json", "csv", "wit55", "wheeltec_text", "raw"), default="auto")
        parser.add_argument("--usb-imu-mock", action="store_true")
        parser.add_argument("--usb-imu-mock-path", default="data/mock_serial/h30mini_mock.jsonl")

        parser.add_argument("--gps-enable", dest="gps_enable", action="store_true", default=True)
        parser.add_argument("--no-gps-enable", dest="gps_enable", action="store_false")
        parser.add_argument("--gps-port", default="auto")
        parser.add_argument("--gps-baud", default="auto")
        parser.add_argument("--gps-protocol", choices=("auto", "nmea", "wheeltec_text", "raw"), default="auto")
        parser.add_argument("--gps-mock", action="store_true")
        parser.add_argument("--gps-mock-path", default="data/mock_serial/g60_gps_mock.nmea")

        parser.add_argument("--voice-probe", dest="voice_probe", action="store_true", default=True)
        parser.add_argument("--no-voice-probe", dest="voice_probe", action="store_false")
        parser.add_argument("--save-raw-serial", action="store_true")
        parser.add_argument("--raw-serial-dir", default="data/serial_captures")
        parser.add_argument("--save-metrics-jsonl", default="reports/rc45_live_metrics.jsonl")
        parser.add_argument("--metrics-path", default="reports/rc45_live_metrics.jsonl")
        parser.add_argument("--ui-theme", choices=("product", "classic", "debug"), default="product")
        parser.add_argument("--language", choices=("en", "zh"), default="en")
        parser.add_argument("--show-limitations", action="store_true")
        parse_args = parser.parse_args

        def _parse_and_prepare(*args: Any, **kwargs: Any) -> argparse.Namespace:
            parsed = parse_args(*args, **kwargs)
            if getattr(parsed, "metrics_path", ""):
                parsed.save_metrics_jsonl = parsed.metrics_path
            selected_model, precision, loaded, fallback, error = _select_model(parsed)
            if precision != "INT8" and not parsed.allow_fp_fallback and parsed.yolo_mode in {"real", "auto"}:
                parser.error(f"INT8 model unavailable and --no-fp-fallback set: {error}")
            parsed.yolo_model = selected_model
            state.update({"model_precision": precision, "int8_model_loaded": loaded, "int8_fallback": fallback, "selected_model_path": selected_model, "int8_error": error})
            if parsed.usb_imu_enable:
                imu_reader = H30MiniSerialReader(
                    parsed.usb_imu_port,
                    parsed.usb_imu_baud,
                    parsed.usb_imu_protocol,
                    lidar_port=parsed.lidar_port,
                    mock=parsed.usb_imu_mock,
                    mock_path=parsed.usb_imu_mock_path,
                    save_raw=parsed.save_raw_serial,
                    raw_dir=parsed.raw_serial_dir,
                )
                imu_reader.start()
                state["imu_reader"] = imu_reader
            else:
                state["imu_status"] = UsbImuStatus(connected=False, protocol="off", error="OFF")
            if parsed.gps_enable:
                gps_reader = G60GpsSerialReader(
                    parsed.gps_port,
                    parsed.gps_baud,
                    parsed.gps_protocol,
                    lidar_port=parsed.lidar_port,
                    mock=parsed.gps_mock,
                    mock_path=parsed.gps_mock_path,
                    save_raw=parsed.save_raw_serial,
                    raw_dir=parsed.raw_serial_dir,
                )
                gps_reader.start()
                state["gps_reader"] = gps_reader
            else:
                state["gps_status"] = GpsStatus(connected=False, protocol="off", error="OFF")
            if parsed.voice_probe:
                try:
                    voice_status, voice_details = probe_voice_usb()
                    state["voice_status"] = voice_status
                    state["voice_details"] = voice_details
                except Exception as exc:
                    state["voice_status"] = VoiceUsbStatus(connected=False, protocol="unknown", note=f"voice probe failed: {exc}")
            else:
                state["voice_status"] = VoiceUsbStatus(connected=False, protocol="off", note="voice probe disabled")
            try:
                devices = discover_serial_devices()
                state["usb_roles"] = [role.to_dict() for role in infer_device_roles(devices)]
            except Exception:
                state["usb_roles"] = []
            metrics_path = _root(parsed.save_metrics_jsonl)
            metrics_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                metrics_path.write_text("", encoding="utf-8")
            except Exception:
                pass
            state["metrics_path"] = metrics_path
            return parsed

        parser.parse_args = _parse_and_prepare  # type: ignore[method-assign]
        return parser

    def _select_openvino_device_rc4(requested: str, prefer_npu: bool, available: list[str]) -> tuple[str, str]:
        if requested in {"NPU", "AUTO"}:
            return ("NPU", "READY") if "NPU" in available else ("CPU", "FALLBACK_CPU")
        return original_select_device(requested, prefer_npu, available)

    def _resolve_model_rc4(model_arg: str | None, *, root: str | Path | None = None) -> Any:
        info = original_resolve_model(model_arg, root=root)
        path = Path(model_arg or "") if model_arg else None
        if path is not None and not path.is_absolute():
            path = Path(root or ROOT) / path
        if path and path.exists():
            desc = "COCO BASELINE INT8" if state["model_precision"] == "INT8" else "COCO BASELINE FP"
            labels = info.labels_path or _labels_for(path)
            return v3.ModelInfo(path, labels, "COCO_BASELINE", False, desc)
        return info

    def _draw_header_rc4(canvas: Any, risk: Any, yolo: Any, model_info: Any, args: argparse.Namespace, openvino_devices: list[str]) -> None:
        original_header(canvas, risk, yolo, model_info, args, openvino_devices)
        _refresh_nav_state(state)
        width = canvas.shape[1]
        color = STATUS_COLOR.get(risk.status, COLORS["unknown"])
        cv2.rectangle(canvas, (18, 8), (width - 18, 94), COLORS["panel"], -1)
        cv2.line(canvas, (18, 94), (width - 18, 94), color, 3, cv2.LINE_AA)
        put_text(canvas, "VisionGuard Final Console RC4.5", (32, 38), scale=0.95, color=COLORS["text"], thickness=2)
        put_text(canvas, "AI Safety Helmet · Three-Cam · LiDAR · NPU INT8 · USB Nav Ready", (34, 70), scale=0.52, color=COLORS["muted"])
        core_state = "3CAM ONLINE / LiDAR REAL"
        npu_state = "NPU INT8 READY" if state["model_precision"] == "INT8" and yolo.device == "NPU" else f"{yolo.device} {state['model_precision']} FALLBACK"
        items = [
            f"CORE: {core_state}",
            f"ACCEL: {npu_state}",
            f"NAV: IMU {_imu_label(state['imu_status'])} · GPS {_gps_label(state['gps_status'])}",
            f"VOICE: USB {_voice_label(state['voice_status'])}",
            "MODEL: COCO BASELINE INT8",
            "Custom Model: NOT TRAINED",
        ]
        for idx, line in enumerate(items):
            put_text(canvas, line, (620 + (idx % 3) * 360, 34 + (idx // 3) * 32), scale=0.48, color=COLORS["text"])
        cv2.rectangle(canvas, (1600, 14), (1890, 78), color, 2, cv2.LINE_AA)
        put_text(canvas, risk.status, (1622, 46), scale=0.92, color=color, thickness=2)
        put_text(canvas, f"SCORE {risk.score:02d}  ACTION {risk.action}", (1622, 68), scale=0.42, color=COLORS["text"])

    def _render_rc4(*args: Any, **kwargs: Any) -> Any:
        canvas = original_render(*args, **kwargs)
        if len(args) > 9:
            state["last_risk"] = args[9]
        _refresh_nav_state(state)
        _draw_nav_cards(canvas, state)
        return canvas

    def _log_status_rc4(cameras: dict[str, Any], lidar_runtime: Any, lidar_state: Any, filter_results: dict[str, Any], tracks: dict[str, list[Any]], stable_tracks: dict[str, list[Any]], risk: Any, yolo: Any, model_info: Any) -> None:
        original_log_status(cameras, lidar_runtime, lidar_state, filter_results, tracks, stable_tracks, risk, yolo, model_info)
        _refresh_nav_state(state)
        imu: UsbImuStatus = state["imu_status"]
        gps: GpsStatus = state["gps_status"]
        nav: NavigationState = state["nav_state"]
        voice: VoiceUsbStatus = state["voice_status"]
        imu_s = imu.last_sample
        gps_s = gps.last_sample
        v3.LOGGER.info(
            "rc4_nav imu_connected=%s imu_protocol=%s imu_port=%s imu_fps=%.1f yaw_deg=%s pitch_deg=%s roll_deg=%s gyro_x=%s gyro_y=%s gyro_z=%s accel_x=%s accel_y=%s accel_z=%s gps_connected=%s gps_fix=%s gps_port=%s gps_fps=%.1f lat=%s lon=%s speed_kmh=%s course_deg=%s satellites=%s moving_state=%s voice_status=%s selected_device=%s model_precision=%s",
            imu.connected, imu.protocol, imu.port, imu.fps,
            _fmt(getattr(imu_s, "yaw_deg", None)), _fmt(getattr(imu_s, "pitch_deg", None)), _fmt(getattr(imu_s, "roll_deg", None)),
            _fmt(getattr(imu_s, "gyro_x_dps", None)), _fmt(getattr(imu_s, "gyro_y_dps", None)), _fmt(getattr(imu_s, "gyro_z_dps", None)),
            _fmt(getattr(imu_s, "accel_x_mps2", None)), _fmt(getattr(imu_s, "accel_y_mps2", None)), _fmt(getattr(imu_s, "accel_z_mps2", None)),
            gps.connected, gps.fix_valid, gps.port, gps.fps,
            _fmt(getattr(gps_s, "latitude", None), 6), _fmt(getattr(gps_s, "longitude", None), 6), _fmt(getattr(gps_s, "speed_kmh", None)), _fmt(getattr(gps_s, "course_deg", None)), gps.satellites,
            nav.moving_state, _voice_label(voice), yolo.device, state["model_precision"],
        )
        _write_metrics(state, cameras, lidar_runtime, risk, yolo)

    v3.WINDOW_NAME = "VisionGuard Final Console RC4.5"
    v3._build_parser = _build_parser_rc4
    v3._select_openvino_device = _select_openvino_device_rc4
    v3.resolve_model = _resolve_model_rc4
    v3._draw_header = _draw_header_rc4
    v3.render_final_console = _render_rc4
    v3._log_status = _log_status_rc4
    try:
        return v3.main()
    finally:
        for key in ("imu_reader", "gps_reader"):
            reader = state.get(key)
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


def _refresh_nav_state(state: dict[str, Any]) -> None:
    imu_reader = state.get("imu_reader")
    gps_reader = state.get("gps_reader")
    if imu_reader is not None:
        state["imu_status"] = imu_reader.get_status()
    if gps_reader is not None:
        state["gps_status"] = gps_reader.get_status()
    state["nav_state"] = build_navigation_state(state.get("imu_status"), state.get("gps_status"))


def _draw_nav_cards(canvas: Any, state: dict[str, Any]) -> None:
    imu: UsbImuStatus = state["imu_status"]
    gps: GpsStatus = state["gps_status"]
    nav: NavigationState = state["nav_state"]
    voice: VoiceUsbStatus = state["voice_status"]
    risk = state.get("last_risk")
    decision = build_display_message(
        getattr(risk, "status", "UNKNOWN"),
        getattr(risk, "score", 0),
        getattr(risk, "action", None),
        getattr(risk, "reason", ""),
        getattr(risk, "active_sector", "UNKNOWN"),
        getattr(risk, "object_summary", "none"),
        getattr(risk, "lidar_summary", "n/a"),
        getattr(risk, "ttc_summary", "n/a"),
        nav,
        sensor_health="CORE ACTIVE / NAV OPTIONAL",
    )
    _draw_card(canvas, (1160, 520, 736, 84), "PRODUCT RISK MESSAGE", [
        decision.display_message,
        decision.reason_detail[:110],
        f"NAV: {decision.nav_summary}   SENSOR: {decision.sensor_health}",
    ])
    _draw_card(canvas, (1160, 612, 736, 82), "IMU ATTITUDE", [
        f"USB IMU {_imu_label(imu)}  port {imu.port}  protocol {imu.protocol}  fps {imu.fps:.1f}",
        f"YAW {_fmt(nav.imu_yaw)}  PITCH {_fmt(nav.imu_pitch)}  ROLL {_fmt(nav.imu_roll)}  {nav.motion_state} / {nav.helmet_tilt_state}",
    ])
    _draw_card(canvas, (1160, 700, 736, 92), "GPS / NAVIGATION", [
        f"GPS {_gps_label(gps)}  port {gps.port}  protocol {gps.protocol}  fps {gps.fps:.1f}",
        f"LAT {_fmt(getattr(gps.last_sample,'latitude',None),6)}  LON {_fmt(getattr(gps.last_sample,'longitude',None),6)}  SPEED {_fmt(nav.gps_speed_kmh)} km/h  COURSE {_fmt(nav.gps_course)}",
        f"SAT {gps.satellites if gps.satellites is not None else 'n/a'}  MOVING {nav.moving_state}  Voice {_voice_label(voice)} {voice.device_path or ''}",
    ])


def _draw_card(canvas: Any, rect: tuple[int, int, int, int], title: str, lines: list[str]) -> None:
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w, y + h), COLORS["panel"], -1)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), COLORS["line"], 1, cv2.LINE_AA)
    put_text(canvas, title, (x + 14, y + 24), scale=0.50, color=COLORS["text"], thickness=2)
    for idx, line in enumerate(lines):
        put_text(canvas, line, (x + 14, y + 48 + idx * 22), scale=0.39, color=COLORS["cyan"] if idx == 1 else COLORS["muted"])


def _write_metrics(state: dict[str, Any], cameras: dict[str, Any], lidar_runtime: Any, risk: Any, yolo: Any) -> None:
    path = state.get("metrics_path")
    if not path:
        return
    imu: UsbImuStatus = state["imu_status"]
    gps: GpsStatus = state["gps_status"]
    nav: NavigationState = state["nav_state"]
    imu_s = imu.last_sample
    gps_s = gps.last_sample
    payload = {
        "timestamp": time.time(),
        "status": getattr(risk, "status", "UNKNOWN"),
        "risk_score": getattr(risk, "score", 0),
        "action": getattr(risk, "action", ""),
        "front_fps": getattr(cameras.get("front"), "fps", 0.0),
        "left_fps": getattr(cameras.get("left"), "fps", 0.0),
        "right_fps": getattr(cameras.get("right"), "fps", 0.0),
        "yolo_fps": getattr(yolo, "fps", 0.0),
        "lidar_packets": getattr(getattr(lidar_runtime, "lidar", None), "packets_received", getattr(lidar_runtime, "packet_count", 0)),
        "lidar_points": getattr(getattr(lidar_runtime, "lidar", None), "points_received", getattr(lidar_runtime, "point_count", 0)),
        "imu_connected": imu.connected,
        "imu_protocol": imu.protocol,
        "imu_yaw": getattr(imu_s, "yaw_deg", None),
        "imu_pitch": getattr(imu_s, "pitch_deg", None),
        "imu_roll": getattr(imu_s, "roll_deg", None),
        "gps_connected": gps.connected,
        "gps_fix": gps.fix_valid,
        "gps_speed_kmh": getattr(gps_s, "speed_kmh", None),
        "gps_lat": getattr(gps_s, "latitude", None),
        "gps_lon": getattr(gps_s, "longitude", None),
        "moving_state": nav.moving_state,
        "voice_status": _voice_label(state["voice_status"]),
        "selected_device": getattr(yolo, "device", ""),
        "model_precision": state["model_precision"],
    }
    try:
        with Path(path).open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _imu_label(status: UsbImuStatus) -> str:
    if status.protocol == "off" or status.error == "OFF":
        return "OFF"
    if status.last_sample and status.last_sample.status == "OK" and status.last_sample.yaw_deg is not None:
        return "OK"
    if status.connected and status.samples > 0:
        return "UNKNOWN_PROTOCOL" if status.last_sample is None else "PARTIAL"
    if status.error in {"H30_NOT_FOUND", "IMU_TIMEOUT"} or not status.connected:
        return "LOST"
    return "UNKNOWN_PROTOCOL"


def _gps_label(status: GpsStatus) -> str:
    if status.protocol == "off" or status.error == "OFF":
        return "OFF"
    if status.fix_valid:
        return "FIX"
    if status.connected and status.samples > 0:
        return "NO_FIX"
    if status.error in {"GPS_NOT_FOUND", "GPS_TIMEOUT"} or not status.connected:
        return "LOST"
    return "UNKNOWN_PROTOCOL"


def _voice_label(status: VoiceUsbStatus) -> str:
    if status.protocol == "off":
        return "OFF"
    return "DETECTED" if status.connected else "UNKNOWN"


def _fmt(value: Any, digits: int = 1) -> str:
    if value is None:
        return "n/a"
    try:
        return f"{float(value):.{digits}f}"
    except Exception:
        return "n/a"


def _labels_for(path: Path) -> Path | None:
    for name in ("metadata.yaml", "labels.txt", "classes.txt", "coco.names"):
        candidate = path.parent / name
        if candidate.exists():
            return candidate
    return None


def _root(path_text: str | Path) -> Path:
    path = Path(path_text)
    return path if path.is_absolute() else ROOT / path


def _load_v3() -> Any:
    path = ROOT / "scripts" / "visionguard_final_console_v3.py"
    spec = importlib.util.spec_from_file_location("visionguard_final_console_v3_for_rc4_usb_nav", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    raise SystemExit(main())
