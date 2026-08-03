#!/usr/bin/env python3
"""VisionGuard RC8 Live Performance + YOLO + Presentation Console.

RC8 is a new front-end/runtime layer. It reuses existing adapters and fusion
outputs, but does not modify sensor drivers or safety fusion rules.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import math
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore
    np = None  # type: ignore

from visionguard.fusion.rc6_multisensor_fusion import fuse_rc6
from visionguard.runtime.rc8_async_pipeline import RC8Pipeline
from visionguard.ui.rc7_pages import PAGES, render_page
from visionguard.ui.rc7_theme import theme
from visionguard.ui.rc7_widgets import draw_footer, draw_header

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
DEFAULT_H30_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"
DEFAULT_G60_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"
WINDOW_NAME = "VisionGuard RC8 Live Console"
RC7_SCRIPT = ROOT / "scripts" / "visionguard_rc7_multiview_console.py"


def _load_rc7_module() -> Any:
    spec = importlib.util.spec_from_file_location("visionguard_rc7_for_rc8", RC7_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load RC7 console helpers")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


rc7 = _load_rc7_module()
RC7State = rc7.RC7State


class RC8Recorder:
    def __init__(self, args: argparse.Namespace) -> None:
        self.enabled = bool(args.record_csv and args.mode == "live" and (
            args.enable_h30_record or args.enable_g60_record or args.enable_lidar or args.enable_cameras
        ))
        self.path: Path | None = None
        self.file: Any = None
        self.writer: csv.DictWriter | None = None
        self.samples = 0
        if self.enabled:
            record_dir = Path(args.record_dir)
            if not record_dir.is_absolute():
                record_dir = ROOT / record_dir
            record_dir.mkdir(parents=True, exist_ok=True)
            session = (args.session_name or "").strip() or time.strftime("rc8_%Y%m%d_%H%M%S")
            self.path = record_dir / f"{session}.csv"
            self.file = self.path.open("w", newline="", encoding="utf-8")
            self.writer = csv.DictWriter(self.file, fieldnames=_record_fields())
            self.writer.writeheader()

    def write(self, state: Any) -> None:
        if not self.writer:
            return
        self.writer.writerow({field: _state_field(state, field) for field in _record_fields()})
        self.samples += 1
        state.samples_recorded = self.samples

    def close(self) -> None:
        if self.file:
            self.file.close()
            self.file = None


class RC8ScreenshotExporter:
    def __init__(self, args: argparse.Namespace, colors: dict[str, tuple[int, int, int]]) -> None:
        self.enabled = bool(args.save_screenshots_dir)
        self.colors = colors
        self.interval = float(args.screenshot_every_sec or 0.0)
        self.dir: Path | None = None
        self.last_elapsed: float | None = None
        self.saved = 0
        if self.enabled:
            self.dir = Path(args.save_screenshots_dir)
            if not self.dir.is_absolute():
                self.dir = ROOT / self.dir
            self.dir.mkdir(parents=True, exist_ok=True)

    def maybe_save(self, state: Any, force: bool = False) -> None:
        if not self.enabled:
            return
        if cv2 is None or np is None:
            print("RC8_SCREENSHOT_WARNING reason=cv2_or_numpy_unavailable")
            return
        if not force and not self._due(state.elapsed_s):
            return
        assert self.dir is not None
        path = self.dir / f"rc8_{state.mode}_{state.page}_{self.saved + 1:06d}_{int(state.elapsed_s * 1000):06d}.png"
        try:
            canvas = _render_rc8(state, self.colors)
            if cv2.imwrite(str(path), canvas):
                self.saved += 1
                self.last_elapsed = state.elapsed_s
                print(f"RC8_SCREENSHOT_SAVED path={path}")
            else:
                print(f"RC8_SCREENSHOT_WARNING path={path} reason=imwrite_failed")
        except Exception as exc:  # noqa: BLE001 - screenshot failure should not crash runtime
            print(f"RC8_SCREENSHOT_WARNING path={path} reason={exc}")

    def _due(self, elapsed_s: float) -> bool:
        if self.last_elapsed is None:
            return True
        if self.interval <= 0:
            return False
        return elapsed_s - self.last_elapsed >= self.interval

    def summary(self) -> None:
        if self.enabled:
            print(f"RC8_SCREENSHOT_SUMMARY saved={self.saved} dir={self.dir}")


def main() -> int:
    args = _parse_args()
    colors = theme(args.theme)
    state = RC7State(
        mode=args.mode,
        page=args.page,
        ui_mode=args.ui_mode,
        window_width=args.window_width,
        window_height=args.window_height,
        front=args.front,
        left=args.left,
        right=args.right,
        lidar_port=args.lidar_port,
        h30_port=args.h30_port,
        g60_port=args.g60_port,
        yolo_mode=args.yolo_mode,
        yolo_device=args.yolo_device,
        h30_fusion_enabled=args.enable_h30_fusion,
        g60_fusion_enabled=args.enable_g60_fusion,
        h30_alert_enabled=False,
        g60_alert_enabled=False,
        record_dir=args.record_dir,
        replay_csv=args.replay_csv or "",
        replay_speed=args.speed,
    )
    state.health_messages = [
        "RC8 presentation/runtime layer; fusion rules unchanged",
        "G60_NO_FIX_NO_RISK=True",
        "H30_YAW_DISPLAY_ONLY=True",
        "G60_COURSE_DISPLAY_ONLY=True",
        "ALERTS_OFF=True",
    ]
    show_window = _show_window(args)
    if args.mode == "replay":
        return _run_replay(args, state, colors, show_window)
    return _run_live(args, state, colors, show_window)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="VisionGuard RC8 Live Performance + YOLO + Presentation Console")
    parser.add_argument("--mode", choices=("live", "replay"), default="live")
    parser.add_argument("--replay-csv", default="")
    parser.add_argument("--page", choices=PAGES, default="overview")
    parser.add_argument("--ui-mode", choices=("presentation", "full", "debug"), default="presentation")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--seconds", type=float, default=0.0)
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--display-scale", type=float, default=1.0)
    parser.add_argument("--window-width", type=int, default=1600)
    parser.add_argument("--window-height", type=int, default=900)
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--theme", choices=("dark", "high-contrast"), default="dark")
    parser.add_argument("--target-ui-fps", type=float, default=20.0)
    parser.add_argument("--profile-latency", action="store_true")
    parser.add_argument("--save-screenshots-dir", default="")
    parser.add_argument("--screenshot-every-sec", type=float, default=0.0)
    parser.add_argument("--camera-layout", choices=("large", "front_focus", "grid"), default="front_focus")
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default=DEFAULT_LIDAR_PORT)
    parser.add_argument("--lidar-baud", type=int, default=230400)
    parser.add_argument("--h30-port", default=DEFAULT_H30_PORT)
    parser.add_argument("--h30-baud", type=int, default=460800)
    parser.add_argument("--g60-port", default=DEFAULT_G60_PORT)
    parser.add_argument("--g60-baud", type=int, default=9600)
    parser.add_argument("--enable-cameras", action="store_true")
    parser.add_argument("--enable-lidar", action="store_true")
    parser.add_argument("--enable-h30-ui", action="store_true")
    parser.add_argument("--enable-h30-record", action="store_true")
    parser.add_argument("--enable-h30-shadow-risk", action="store_true")
    parser.add_argument("--enable-h30-fusion", action="store_true")
    parser.add_argument("--enable-g60-ui", action="store_true")
    parser.add_argument("--enable-g60-record", action="store_true")
    parser.add_argument("--enable-g60-shadow-context", action="store_true")
    parser.add_argument("--enable-g60-fusion", action="store_true")
    parser.add_argument("--g60-stale-seconds", type=float, default=3.0)
    parser.add_argument("--g60-min-satellites", type=int, default=4)
    parser.add_argument("--g60-max-hdop", type=float, default=4.0)
    parser.add_argument("--h30-warn-deg", type=float, default=25.0)
    parser.add_argument("--h30-danger-deg", type=float, default=45.0)
    parser.add_argument("--h30-debounce-seconds", type=float, default=0.5)
    parser.add_argument("--yolo-mode", choices=("off", "real", "mock"), default="off")
    parser.add_argument("--yolo-device", choices=("CPU", "NPU", "AUTO"), default="AUTO")
    parser.add_argument("--prefer-int8", action="store_true")
    parser.add_argument("--yolo-model", default="")
    parser.add_argument("--yolo-cameras", default="front")
    parser.add_argument("--yolo-every-n", type=int, default=3)
    parser.add_argument("--yolo-target-fps", type=float, default=5.0)
    parser.add_argument("--class-profile", default="safety")
    parser.add_argument("--det-thres", type=float, default=0.35)
    parser.add_argument("--record-dir", default="recordings/rc8")
    parser.add_argument("--session-name", default="")
    parser.add_argument("--record-csv", action="store_true", default=True)
    parser.add_argument("--record-jsonl", action="store_true")
    return parser.parse_args()


def _show_window(args: argparse.Namespace) -> bool:
    if args.headless or cv2 is None or np is None:
        return False
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        print("NO_DISPLAY_FALLBACK_HEADLESS")
        return False
    return True


def _run_replay(args: argparse.Namespace, state: Any, colors: dict[str, tuple[int, int, int]], show_window: bool) -> int:
    screenshots = RC8ScreenshotExporter(args, colors)
    csv_path = Path(args.replay_csv)
    if not csv_path.is_absolute():
        csv_path = ROOT / csv_path
    rows = rc7._read_csv(csv_path) if csv_path.exists() else []
    state.latest_csv = str(csv_path)
    state.replay_csv = str(csv_path)
    print(f"mode=REPLAY replay_csv={csv_path} rows={len(rows)} page={state.page} headless={not show_window} hardware_opened=False")
    if not rows:
        screenshots.summary()
        print("RC8_REPLAY_DONE status=NO_ROWS hardware_opened=False")
        return 1
    start_ts = _float(rows[0].get("timestamp_s")) or 0.0
    wall_start = time.monotonic()
    printed_sec = -1
    page_index = PAGES.index(state.page)
    try:
        for row in rows:
            rc7._state_from_row(state, row)
            state.mode = "replay"
            state.ui_mode = args.ui_mode
            state.window_width = args.window_width
            state.window_height = args.window_height
            state.page = PAGES[page_index]
            ts = _float(row.get("timestamp_s")) or start_ts
            state.elapsed_s = max(0.0, ts - start_ts)
            if args.seconds > 0 and state.elapsed_s >= args.seconds:
                break
            target = wall_start + state.elapsed_s / max(0.01, args.speed)
            if target > time.monotonic():
                time.sleep(min(0.05, target - time.monotonic()))
            sec = int(state.elapsed_s)
            if sec != printed_sec:
                printed_sec = sec
                print(_summary_line_rc8(state, hardware_opened=False))
            screenshots.maybe_save(state)
            if show_window:
                canvas = _render_rc8(state, colors)
                _show_canvas(args, canvas)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    break
                page_index = _handle_page_key(key, page_index, state)
        print("RC8_REPLAY_DONE hardware_opened=False")
        return 0
    finally:
        screenshots.summary()
        if show_window:
            cv2.destroyAllWindows()


def _run_live(args: argparse.Namespace, state: Any, colors: dict[str, tuple[int, int, int]], show_window: bool) -> int:
    pipeline = RC8Pipeline(args)
    recorder = RC8Recorder(args)
    screenshots = RC8ScreenshotExporter(args, colors)
    state.record_enabled = recorder.enabled
    state.record_path = str(recorder.path or "")
    state.mode = "live"
    state.ui_mode = args.ui_mode
    state.window_width = args.window_width
    state.window_height = args.window_height
    state.cameras_enabled = bool(args.enable_cameras)
    state.h30_fusion_enabled = bool(args.enable_h30_fusion)
    state.g60_fusion_enabled = bool(args.enable_g60_fusion)
    state.h30_alert_enabled = False
    state.g60_alert_enabled = False
    print(
        "mode=LIVE "
        f"page={state.page} H30_ENABLED={_h30_enabled(args)} G60_ENABLED={_g60_enabled(args)} "
        "H30_ALERT_ENABLED=False G60_ALERT_ENABLED=False ALERTS_OFF=True"
    )
    start = time.monotonic()
    page_index = PAGES.index(state.page)
    target_interval = 1.0 / max(1.0, float(args.target_ui_fps or 20.0))
    ui_tick_t = time.monotonic()
    ui_tick_frames = 0
    ui_fps = 0.0
    last_print = -1
    pipeline.start()
    try:
        while True:
            loop_t = time.monotonic()
            state.elapsed_s = loop_t - start
            if args.seconds > 0 and state.elapsed_s >= args.seconds:
                break
            snap = pipeline.snapshot()
            _apply_snapshot(args, state, snap)
            ui_tick_frames += 1
            if loop_t - ui_tick_t >= 1.0:
                ui_fps = ui_tick_frames / max(loop_t - ui_tick_t, 1e-6)
                ui_tick_t = loop_t
                ui_tick_frames = 0
            setattr(state, "ui_fps", ui_fps)
            loop_latency_ms = (time.monotonic() - loop_t) * 1000.0
            setattr(state, "loop_latency_ms", loop_latency_ms)
            recorder.write(state)
            sec = int(state.elapsed_s)
            if sec != last_print:
                last_print = sec
                print(_summary_line_rc8(state, hardware_opened=True))
            screenshots.maybe_save(state)
            if show_window:
                canvas = _render_rc8(state, colors)
                _show_canvas(args, canvas)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    break
                page_index = _handle_page_key(key, page_index, state, args)
            sleep_s = target_interval - (time.monotonic() - loop_t)
            if sleep_s > 0:
                time.sleep(min(sleep_s, target_interval))
    except KeyboardInterrupt:
        print("RC8_STOP_REQUESTED reason=KeyboardInterrupt")
    finally:
        pipeline.stop()
        recorder.close()
        screenshots.summary()
        if show_window:
            cv2.destroyAllWindows()
    yolo_available = bool(getattr(state, "yolo_real_available", False))
    print(
        "RC8_LIVE_DONE "
        f"main_flow_ok={state.main_flow_ok} samples_recorded={state.samples_recorded} "
        f"record_path={state.record_path} ui_fps={_fmt(getattr(state, 'ui_fps', 0.0))} "
        f"lidar_packets={state.lidar_packets} lidar_points={state.lidar_points_total} "
        f"h30_valid_rate={_fmt(state.h30_valid_rate)} g60_status={state.g60_status} "
        f"YOLO_REAL_AVAILABLE={yolo_available} yolo_device={state.yolo_device} "
        f"yolo_fps={state.yolo_fps} yolo_latency_ms={_fmt(getattr(state, 'yolo_latency_ms', None))} "
        f"detections_count={state.yolo_detections_count} ALERTS_OFF=True"
    )
    return 0


def _apply_snapshot(args: argparse.Namespace, state: Any, snap: dict[str, Any]) -> None:
    cameras = snap.get("cameras", {})
    yolo = snap.get("yolo", {})
    detections_by_cam = yolo.get("detections_by_camera", {}) or {}
    state.camera_frames = {}
    state.camera_open = {}
    state.camera_fps = {}
    setattr(state, "camera_age_ms", {})
    setattr(state, "camera_dropped_count", {})
    for name, cs in cameras.items():
        state.camera_open[name] = bool(cs.get("opened"))
        state.camera_fps[name] = float(cs.get("fps") or 0.0)
        getattr(state, "camera_age_ms")[name] = cs.get("age_ms")
        getattr(state, "camera_dropped_count")[name] = cs.get("dropped_count")
        frame = cs.get("frame")
        if frame is not None:
            dets = detections_by_cam.get(name, [])
            state.camera_frames[name] = _annotate_frame(frame, dets) if dets else frame
    lidar = snap.get("lidar", {})
    state.lidar_status = lidar.get("status", "OFF") or "OFF"
    state.lidar_summary = {
        "nearest_mm": lidar.get("nearest_mm"),
        "front_mm": lidar.get("front_mm"),
        "left_mm": lidar.get("left_mm"),
        "right_mm": lidar.get("right_mm"),
        "back_mm": lidar.get("back_mm"),
    }
    state.lidar_packets = int(lidar.get("lidar_packets") or 0)
    state.lidar_points_total = int(lidar.get("lidar_points") or 0)
    state.lidar_bytes = int(lidar.get("lidar_bytes") or 0)
    state.lidar_points = lidar.get("points_xyz", []) or []
    setattr(state, "lidar_age_ms", lidar.get("age_ms"))
    state.base_risk_status = _base_status_from_lidar(state.lidar_status)
    state.base_risk_score = _score_from_status(state.base_risk_status)
    nearest = state.lidar_summary.get("nearest_mm")
    if state.base_risk_status == "DANGER":
        state.note = f"LiDAR close obstacle {nearest} mm"
    elif state.base_risk_status == "WARNING":
        state.note = f"LiDAR warning range {nearest} mm"
    elif state.base_risk_status == "OK":
        state.note = "LiDAR clear. Continue monitoring."
    else:
        state.note = "Core sensor data incomplete."

    h30 = snap.get("h30", {})
    state.h30_serial_opened = bool(h30.get("opened"))
    state.h30_status = "H30_OK" if h30.get("pose", {}).get("valid") else (h30.get("pose_status") or "OFF")
    pose = h30.get("pose", {}) or {}
    state.h30_pitch = pose.get("pitch_deg")
    state.h30_roll = pose.get("roll_deg")
    state.h30_yaw = pose.get("yaw_deg")
    state.h30_accel_norm = pose.get("accel_norm")
    state.h30_quat_norm = pose.get("quat_norm")
    state.h30_frames = int(h30.get("frames_seen") or 0)
    state.h30_valid_frames = int(h30.get("valid_frames") or 0)
    state.h30_valid_rate = float(h30.get("valid_rate") or 0.0)
    state.h30_pose_status = h30.get("pose_status", "OFF")
    state.h30_pose_score = float(h30.get("pose_score") or 0.0)
    state.h30_fusion_enabled = bool(args.enable_h30_fusion)
    state.h30_alert_enabled = False
    setattr(state, "h30_age_ms", h30.get("age_ms"))
    if state.h30_pitch is not None:
        state.h30_pitch_history.append(state.h30_pitch)
        state.h30_roll_history.append(state.h30_roll)
        state.h30_yaw_history.append(state.h30_yaw)
        state.h30_pitch_history = state.h30_pitch_history[-600:]
        state.h30_roll_history = state.h30_roll_history[-600:]
        state.h30_yaw_history = state.h30_yaw_history[-600:]
    setattr(state, "_h30_risk", h30.get("pose_risk"))

    g60 = snap.get("g60", {})
    state.g60_serial_opened = bool(g60.get("opened"))
    state.g60_status = g60.get("status_text", "OFF") or "OFF"
    state.g60_fix_valid = bool(g60.get("fix_valid"))
    state.g60_fix_quality = g60.get("fix_quality")
    state.g60_rmc_status = g60.get("rmc_status") or ""
    state.g60_latitude = g60.get("latitude_deg")
    state.g60_longitude = g60.get("longitude_deg")
    state.g60_altitude = g60.get("altitude_m")
    state.g60_speed_mps = g60.get("speed_mps")
    state.g60_speed_kmh = float(state.g60_speed_mps) * 3.6 if state.g60_speed_mps is not None else None
    state.g60_course = g60.get("course_deg")
    state.g60_num_satellites = g60.get("num_satellites")
    state.g60_satellites_in_view = g60.get("satellites_in_view")
    state.g60_hdop = g60.get("hdop")
    state.g60_pdop = g60.get("pdop")
    state.g60_vdop = g60.get("vdop")
    state.g60_antenna_status = g60.get("antenna_status") or ""
    state.g60_context_status = g60.get("context_status", "OFF")
    state.g60_context_score = float(g60.get("context_score") or 0.0)
    state.g60_fusion_enabled = bool(args.enable_g60_fusion)
    state.g60_alert_enabled = False
    setattr(state, "g60_age_ms", g60.get("age_ms"))
    if state.g60_fix_valid:
        state.g60_fix_valid_samples += 1
        _update_track(state, state.g60_latitude, state.g60_longitude, state.g60_speed_mps)
    setattr(state, "_g60_context", g60.get("context"))

    state.yolo_mode = yolo.get("mode", args.yolo_mode)
    state.yolo_device = yolo.get("selected_device", args.yolo_device)
    state.yolo_fps = _fmt(yolo.get("fps"))
    state.yolo_model_fps = _fmt(yolo.get("fps"))
    state.yolo_detections_count = int(yolo.get("detections_count") or 0)
    setattr(state, "yolo_latency_ms", yolo.get("latency_ms"))
    setattr(state, "yolo_real_available", bool(yolo.get("real_available")))
    setattr(state, "yolo_error", yolo.get("error", ""))
    setattr(state, "yolo_model", yolo.get("selected_model", ""))
    setattr(state, "yolo_every_n", yolo.get("every_n"))
    setattr(state, "yolo_target_fps", yolo.get("target_fps"))
    _update_fusion(args, state)
    state.main_flow_ok = True
    state.health_messages = _health_messages(args, state)


def _update_fusion(args: argparse.Namespace, state: Any) -> None:
    fusion = fuse_rc6(
        base_risk_status=state.base_risk_status,
        base_risk_score=state.base_risk_score,
        h30_pose_result=getattr(state, "_h30_risk", None),
        g60_context_result=getattr(state, "_g60_context", None),
        enable_h30_fusion=bool(args.enable_h30_fusion),
        enable_g60_context=bool(args.enable_g60_ui or args.enable_g60_record or args.enable_g60_shadow_context or args.enable_g60_fusion),
        enable_g60_fusion=bool(args.enable_g60_fusion),
        enable_alerts=False,
    )
    state.final_risk_status = fusion.final_risk_status if (args.enable_h30_fusion or args.enable_g60_fusion) else state.base_risk_status
    state.final_risk_score = fusion.final_risk_score if (args.enable_h30_fusion or args.enable_g60_fusion) else state.base_risk_score
    state.risk_sources = fusion.risk_sources


def _render_rc8(state: Any, colors: dict[str, tuple[int, int, int]]) -> Any:
    if cv2 is None or np is None:
        raise RuntimeError("cv2_or_numpy_unavailable")
    canvas = np.zeros((state.window_height, state.window_width, 3), dtype=np.uint8)
    canvas[:] = colors["bg"]
    draw_header(
        canvas,
        "VisionGuard RC8",
        state.page,
        state.elapsed_s,
        state.base_risk_status,
        state.final_risk_status,
        "REC ON" if state.record_enabled else "REC OFF",
        state.mode,
        colors,
    )
    render_page(canvas, state, state.page, colors)
    draw_footer(canvas, colors)
    if getattr(state, "ui_mode", "presentation") == "debug":
        _draw_performance_overlay(canvas, state, colors)
    return canvas


def _draw_performance_overlay(canvas: Any, state: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    if cv2 is None:
        return
    lines = [
        f"UI { _fmt(getattr(state, 'ui_fps', None)) } FPS loop { _fmt(getattr(state, 'loop_latency_ms', None)) } ms",
        f"CAM F/L/R { _fmt(state.camera_fps.get('front_main')) }/{ _fmt(state.camera_fps.get('rear_left')) }/{ _fmt(state.camera_fps.get('rear_right')) } FPS",
        f"YOLO {state.yolo_mode.upper()} dev={state.yolo_device} fps={state.yolo_fps} lat={_fmt(getattr(state, 'yolo_latency_ms', None))} ms det={state.yolo_detections_count}",
        f"AGES lidar={_fmt(getattr(state, 'lidar_age_ms', None))} h30={_fmt(getattr(state, 'h30_age_ms', None))} g60={_fmt(getattr(state, 'g60_age_ms', None))} ms",
    ]
    x, y = 24, canvas.shape[0] - 138
    cv2.rectangle(canvas, (x - 8, y - 26), (x + 820, y + 94), colors.get("panel", (20, 20, 20)), -1)
    cv2.rectangle(canvas, (x - 8, y - 26), (x + 820, y + 94), colors.get("info", (180, 180, 180)), 1)
    for i, line in enumerate(lines):
        cv2.putText(canvas, line, (x, y + i * 26), cv2.FONT_HERSHEY_SIMPLEX, 0.62, colors.get("text", (230, 230, 230)), 1, cv2.LINE_AA)


def _show_canvas(args: argparse.Namespace, canvas: Any) -> None:
    shown = rc7._scale(canvas, args.display_scale)
    cv2.imshow(WINDOW_NAME, shown)
    if args.fullscreen:
        try:
            cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        except Exception:
            pass


def _handle_page_key(key: int, page_index: int, state: Any, args: argparse.Namespace | None = None) -> int:
    if key == 9:
        page_index = (page_index + 1) % len(PAGES)
    elif key in (ord("b"), ord("B")):
        page_index = (page_index - 1) % len(PAGES)
    elif key in rc7._PAGE_KEYS:
        page_index = rc7._PAGE_KEYS[key]
    elif key in (ord("d"), ord("D")) and args is not None:
        state.ui_mode = "debug" if state.ui_mode != "debug" else args.ui_mode
    elif key in (ord("r"), ord("R")):
        state.event_markers += 1
        print(f"EVENT_MARKER mode={state.mode} elapsed={state.elapsed_s:.1f}s count={state.event_markers}")
    state.page = PAGES[page_index]
    return page_index


def _annotate_frame(frame: Any, detections: List[Any]) -> Any:
    if cv2 is None:
        return frame
    out = frame.copy()
    for det in detections:
        try:
            x1, y1, x2, y2 = int(det.x1), int(det.y1), int(det.x2), int(det.y2)
            label = f"{det.class_name} {float(det.confidence):.2f}"
        except Exception:
            continue
        color = (64, 220, 120)
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
        cv2.rectangle(out, (x1, max(0, y1 - th - 8)), (x1 + tw + 8, y1), color, -1)
        cv2.putText(out, label, (x1 + 4, max(14, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (5, 8, 10), 1, cv2.LINE_AA)
    return out


def _summary_line_rc8(state: Any, hardware_opened: bool) -> str:
    ages = getattr(state, "camera_age_ms", {})
    dropped = getattr(state, "camera_dropped_count", {})
    yolo_available = bool(getattr(state, "yolo_real_available", False))
    yolo_error = getattr(state, "yolo_error", "") or "none"
    return (
        "RC8_STATUS "
        f"mode={state.mode.upper()} page={state.page} elapsed={state.elapsed_s:.1f}s "
        f"base={state.base_risk_status}/{_fmt(state.base_risk_score)} final={state.final_risk_status}/{_fmt(state.final_risk_score)} "
        f"sources={'+'.join(state.risk_sources)} hardware_opened={hardware_opened} "
        f"ui_fps={_fmt(getattr(state, 'ui_fps', None))} loop_latency_ms={_fmt(getattr(state, 'loop_latency_ms', None))} "
        f"camera_open_front={state.camera_open.get('front_main', False)} camera_open_left={state.camera_open.get('rear_left', False)} camera_open_right={state.camera_open.get('rear_right', False)} "
        f"camera_fps_front={_fmt(state.camera_fps.get('front_main'))} camera_fps_left={_fmt(state.camera_fps.get('rear_left'))} camera_fps_right={_fmt(state.camera_fps.get('rear_right'))} "
        f"camera_age_ms_front={_fmt(ages.get('front_main'))} dropped_front={dropped.get('front_main', 0)} "
        f"lidar_packets={state.lidar_packets} lidar_points={state.lidar_points_total} lidar_age_ms={_fmt(getattr(state, 'lidar_age_ms', None))} "
        f"h30_serial_opened={state.h30_serial_opened} h30_valid_rate={_fmt(state.h30_valid_rate)} h30_age_ms={_fmt(getattr(state, 'h30_age_ms', None))} "
        f"g60_serial_opened={state.g60_serial_opened} g60_status={state.g60_status} g60_age_ms={_fmt(getattr(state, 'g60_age_ms', None))} "
        f"YOLO_REAL_AVAILABLE={yolo_available} yolo_mode={state.yolo_mode} yolo_device={state.yolo_device} "
        f"yolo_fps={state.yolo_fps} yolo_latency_ms={_fmt(getattr(state, 'yolo_latency_ms', None))} detections_count={state.yolo_detections_count} yolo_error={yolo_error} "
        "ALERTS_OFF=True G60_NO_FIX_NO_RISK=True H30_YAW_DISPLAY_ONLY=True G60_COURSE_DISPLAY_ONLY=True"
    )


def _record_fields() -> List[str]:
    return [
        "timestamp_s", "elapsed_s", "mode", "page",
        "base_risk_status", "base_risk_score", "final_risk_status", "final_risk_score", "risk_sources",
        "lidar_nearest_mm", "lidar_front_mm", "lidar_left_mm", "lidar_right_mm", "lidar_back_mm", "lidar_packets", "lidar_points", "lidar_age_ms",
        "h30_valid", "h30_pitch_deg", "h30_roll_deg", "h30_yaw_deg", "h30_accel_norm", "h30_quat_norm", "h30_valid_rate", "h30_pose_status", "h30_pose_score", "h30_age_ms",
        "g60_status", "g60_fix_valid", "g60_fix_quality", "g60_rmc_status", "g60_latitude_deg", "g60_longitude_deg", "g60_altitude_m", "g60_speed_mps", "g60_course_deg", "g60_num_satellites", "g60_satellites_in_view", "g60_hdop", "g60_pdop", "g60_vdop", "g60_antenna_status", "g60_context_status", "g60_context_score", "g60_age_ms",
        "yolo_mode", "yolo_device", "yolo_model", "yolo_fps", "yolo_latency_ms", "yolo_detections_count", "yolo_real_available", "yolo_error",
        "camera_fps_front", "camera_fps_left", "camera_fps_right", "camera_age_ms_front", "camera_age_ms_left", "camera_age_ms_right", "ui_fps", "loop_latency_ms", "samples_recorded",
    ]


def _state_field(state: Any, field: str) -> Any:
    cams_age = getattr(state, "camera_age_ms", {})
    mapping = {
        "timestamp_s": f"{time.time():.6f}",
        "elapsed_s": f"{state.elapsed_s:.3f}",
        "mode": state.mode,
        "page": state.page,
        "base_risk_status": state.base_risk_status,
        "base_risk_score": state.base_risk_score,
        "final_risk_status": state.final_risk_status,
        "final_risk_score": state.final_risk_score,
        "risk_sources": "+".join(state.risk_sources),
        "lidar_nearest_mm": state.lidar_summary.get("nearest_mm"),
        "lidar_front_mm": state.lidar_summary.get("front_mm"),
        "lidar_left_mm": state.lidar_summary.get("left_mm"),
        "lidar_right_mm": state.lidar_summary.get("right_mm"),
        "lidar_back_mm": state.lidar_summary.get("back_mm"),
        "lidar_packets": state.lidar_packets,
        "lidar_points": state.lidar_points_total,
        "lidar_age_ms": getattr(state, "lidar_age_ms", ""),
        "h30_valid": state.h30_status == "H30_OK",
        "h30_pitch_deg": state.h30_pitch,
        "h30_roll_deg": state.h30_roll,
        "h30_yaw_deg": state.h30_yaw,
        "h30_accel_norm": state.h30_accel_norm,
        "h30_quat_norm": state.h30_quat_norm,
        "h30_valid_rate": state.h30_valid_rate,
        "h30_pose_status": state.h30_pose_status,
        "h30_pose_score": state.h30_pose_score,
        "h30_age_ms": getattr(state, "h30_age_ms", ""),
        "g60_status": state.g60_status,
        "g60_fix_valid": state.g60_fix_valid,
        "g60_fix_quality": state.g60_fix_quality,
        "g60_rmc_status": state.g60_rmc_status,
        "g60_latitude_deg": state.g60_latitude,
        "g60_longitude_deg": state.g60_longitude,
        "g60_altitude_m": state.g60_altitude,
        "g60_speed_mps": state.g60_speed_mps,
        "g60_course_deg": state.g60_course,
        "g60_num_satellites": state.g60_num_satellites,
        "g60_satellites_in_view": state.g60_satellites_in_view,
        "g60_hdop": state.g60_hdop,
        "g60_pdop": state.g60_pdop,
        "g60_vdop": state.g60_vdop,
        "g60_antenna_status": state.g60_antenna_status,
        "g60_context_status": state.g60_context_status,
        "g60_context_score": state.g60_context_score,
        "g60_age_ms": getattr(state, "g60_age_ms", ""),
        "yolo_mode": state.yolo_mode,
        "yolo_device": state.yolo_device,
        "yolo_model": getattr(state, "yolo_model", ""),
        "yolo_fps": state.yolo_fps,
        "yolo_latency_ms": getattr(state, "yolo_latency_ms", ""),
        "yolo_detections_count": state.yolo_detections_count,
        "yolo_real_available": getattr(state, "yolo_real_available", False),
        "yolo_error": getattr(state, "yolo_error", ""),
        "camera_fps_front": state.camera_fps.get("front_main"),
        "camera_fps_left": state.camera_fps.get("rear_left"),
        "camera_fps_right": state.camera_fps.get("rear_right"),
        "camera_age_ms_front": cams_age.get("front_main"),
        "camera_age_ms_left": cams_age.get("rear_left"),
        "camera_age_ms_right": cams_age.get("rear_right"),
        "ui_fps": getattr(state, "ui_fps", ""),
        "loop_latency_ms": getattr(state, "loop_latency_ms", ""),
        "samples_recorded": state.samples_recorded,
    }
    return mapping.get(field, "")


def _health_messages(args: argparse.Namespace, state: Any) -> List[str]:
    messages = [
        "RC8 presentation/runtime layer; fusion rules unchanged",
        "G60_NO_FIX_NO_RISK=True",
        "H30_YAW_DISPLAY_ONLY=True",
        "G60_COURSE_DISPLAY_ONLY=True",
        "ALERTS_OFF=True",
    ]
    if state.yolo_mode == "off":
        messages.append("YOLO OFF intentional. Use run_rc8_live_yolo_demo.sh for real YOLO.")
    elif getattr(state, "yolo_error", ""):
        messages.append(f"YOLO status: {getattr(state, 'yolo_error')}")
    if state.g60_status in {"G60_NO_FIX", "NO_FIX"}:
        messages.append("Indoor G60_NO_FIX is normal and does not affect risk.")
    return messages


def _update_track(state: Any, lat: Any, lon: Any, speed: Any) -> None:
    try:
        if lat is None or lon is None:
            return
        lat_f, lon_f = float(lat), float(lon)
        if state.g60_origin is None:
            state.g60_origin = (lat_f, lon_f)
        lat0, lon0 = state.g60_origin
        north = (lat_f - lat0) * 111_320.0
        east = (lon_f - lon0) * 111_320.0 * math.cos(math.radians(lat0))
        if state.g60_track:
            pe, pn = state.g60_track[-1]
            state.g60_distance_m += math.hypot(east - pe, north - pn)
        state.g60_track.append((east, north))
        state.g60_track = state.g60_track[-1000:]
        if speed is not None:
            state.g60_max_speed_mps = max(state.g60_max_speed_mps, float(speed))
    except Exception:
        return


def _base_status_from_lidar(status: str) -> str:
    value = str(status or "UNKNOWN").upper()
    if value in {"DANGER", "WARNING", "OK"}:
        return value
    if value == "OFF":
        return "UNKNOWN"
    return "UNKNOWN"


def _score_from_status(status: str) -> float:
    value = str(status or "UNKNOWN").upper()
    if value == "DANGER":
        return 1.0
    if value == "WARNING":
        return 0.5
    return 0.0


def _h30_enabled(args: argparse.Namespace) -> bool:
    return bool(args.enable_h30_ui or args.enable_h30_record or args.enable_h30_shadow_risk or args.enable_h30_fusion)


def _g60_enabled(args: argparse.Namespace) -> bool:
    return bool(args.enable_g60_ui or args.enable_g60_record or args.enable_g60_shadow_context or args.enable_g60_fusion)


def _float(value: Any) -> float | None:
    try:
        if value in (None, ""):
            return None
        out = float(value)
        if math.isfinite(out):
            return out
    except Exception:
        return None
    return None


def _fmt(value: Any) -> str:
    try:
        if value is None or value == "":
            return "n/a"
        out = float(value)
        if not math.isfinite(out):
            return "n/a"
        return f"{out:.2f}"
    except Exception:
        return str(value) if value not in (None, "") else "n/a"


if __name__ == "__main__":
    raise SystemExit(main())
