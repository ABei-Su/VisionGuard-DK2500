#!/usr/bin/env python3
"""VisionGuard RC7 Multi-View Operator Console.

RC7 is a front-end layer. It does not modify RC6 fusion rules or sensor drivers.
Live mode opens only explicitly enabled hardware. Replay mode reads CSV only.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import math
import os
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

try:
    import cv2
    import numpy as np
except Exception:  # pragma: no cover
    cv2 = None
    np = None

from visionguard.fusion.g60_context import evaluate_g60_context
from visionguard.fusion.h30_pose_risk import H30PoseRiskEvaluator
from visionguard.fusion.rc6_multisensor_fusion import fuse_rc6
from visionguard.gnss.g60_adapter import DEFAULT_G60_BAUD, DEFAULT_G60_PORT, G60Adapter
from visionguard.imu.h30_adapter import DEFAULT_H30_YIS_BAUD, DEFAULT_H30_YIS_PORT, H30PoseAdapter, pose_from_frame
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.lidar.types import LidarPoint
from visionguard.ui.rc7_pages import PAGES, render_page
from visionguard.ui.rc7_theme import theme
from visionguard.ui.rc7_widgets import draw_footer, draw_header

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
BASE_HUD_PATH = ROOT / "scripts" / "visionguard_hud_threecam_lidar.py"
WINDOW_NAME = "VisionGuard RC7 Multi-View Console"


@dataclass
class RC7State:
    mode: str = "live"
    page: str = "overview"
    ui_mode: str = "full"
    window_width: int = 1280
    window_height: int = 720
    elapsed_s: float = 0.0
    base_risk_status: str = "UNKNOWN"
    base_risk_score: float = 0.0
    final_risk_status: str = "UNKNOWN"
    final_risk_score: float = 0.0
    note: str = "waiting"
    risk_sources: list[str] = field(default_factory=list)
    main_flow_ok: bool = True
    front: str = "/dev/video0"
    left: str = "/dev/video2"
    right: str = "/dev/video4"
    width: int = 1280
    height: int = 720
    cameras_enabled: bool = False
    camera_open: dict[str, bool] = field(default_factory=dict)
    camera_fps: dict[str, float] = field(default_factory=dict)
    camera_frames: dict[str, Any] = field(default_factory=dict)
    lidar_port: str = DEFAULT_LIDAR_PORT
    lidar_status: str = "OFF"
    lidar_summary: dict[str, Any] = field(default_factory=dict)
    lidar_points: list[Any] = field(default_factory=list)
    lidar_packets: int = 0
    lidar_points_total: int = 0
    lidar_bytes: int = 0
    h30_port: str = DEFAULT_H30_YIS_PORT
    h30_status: str = "OFF"
    h30_serial_opened: bool = False
    h30_pitch: float | None = None
    h30_roll: float | None = None
    h30_yaw: float | None = None
    h30_accel_norm: float | None = None
    h30_quat_norm: float | None = None
    h30_valid_rate: float = 0.0
    h30_frames: int = 0
    h30_valid_frames: int = 0
    h30_pose_status: str = "OFF"
    h30_pose_score: float = 0.0
    h30_fusion_enabled: bool = False
    h30_alert_enabled: bool = False
    h30_pitch_history: list[float | None] = field(default_factory=list)
    h30_roll_history: list[float | None] = field(default_factory=list)
    h30_yaw_history: list[float | None] = field(default_factory=list)
    g60_port: str = DEFAULT_G60_PORT
    g60_status: str = "OFF"
    g60_serial_opened: bool = False
    g60_fix_valid: bool = False
    g60_fix_quality: Any = None
    g60_rmc_status: str = ""
    g60_latitude: Any = None
    g60_longitude: Any = None
    g60_altitude: Any = None
    g60_speed_mps: Any = None
    g60_speed_kmh: float | None = None
    g60_course: Any = None
    g60_num_satellites: Any = None
    g60_satellites_in_view: Any = None
    g60_hdop: Any = None
    g60_pdop: Any = None
    g60_vdop: Any = None
    g60_antenna_status: str = ""
    g60_context_status: str = "OFF"
    g60_context_score: float = 0.0
    g60_fusion_enabled: bool = False
    g60_alert_enabled: bool = False
    g60_fix_valid_samples: int = 0
    g60_track: list[tuple[float, float]] = field(default_factory=list)
    g60_origin: tuple[float, float] | None = None
    g60_distance_m: float = 0.0
    g60_max_speed_mps: float = 0.0
    yolo_mode: str = "off"
    yolo_device: str = "CPU"
    yolo_fps: str = "n/a"
    yolo_model_fps: str = "n/a"
    yolo_detections_count: int = 0
    record_enabled: bool = False
    record_path: str = ""
    record_dir: str = "recordings/rc7"
    samples_recorded: int = 0
    replay_csv: str = ""
    replay_speed: float = 1.0
    paused: bool = False
    event_markers: int = 0
    latest_csv: str = ""
    csv_missing_fields: str = "n/a"
    csv_empty_values: str = "n/a"
    health_time: str = ""
    health_messages: list[str] = field(default_factory=list)


class Recorder:
    def __init__(self, args: argparse.Namespace) -> None:
        self.enabled = bool(args.record_csv and (args.enable_h30_record or args.enable_g60_record))
        self.path: Path | None = None
        self.file: Any = None
        self.writer: csv.DictWriter | None = None
        self.samples = 0
        if self.enabled:
            record_dir = Path(args.record_dir)
            if not record_dir.is_absolute():
                record_dir = ROOT / record_dir
            record_dir.mkdir(parents=True, exist_ok=True)
            session = args.session_name.strip() or time.strftime("rc7_%Y%m%d_%H%M%S")
            self.path = record_dir / f"{session}.csv"
            self.file = self.path.open("w", newline="", encoding="utf-8")
            self.writer = csv.DictWriter(self.file, fieldnames=_record_fields())
            self.writer.writeheader()

    def write(self, state: RC7State) -> None:
        if not self.writer:
            return
        self.writer.writerow({field: _state_field(state, field) for field in _record_fields()})
        self.samples += 1
        state.samples_recorded = self.samples

    def close(self) -> None:
        if self.file:
            self.file.close()
            self.file = None


class ScreenshotExporter:
    def __init__(self, args: argparse.Namespace, colors: dict[str, tuple[int, int, int]]) -> None:
        self.enabled = bool(args.save_screenshots_dir)
        self.colors = colors
        self.dir: Path | None = None
        self.interval = float(args.screenshot_every_sec or 0.0)
        self.last_elapsed: float | None = None
        self.saved = 0
        self.warned_unavailable = False
        if self.enabled:
            self.dir = Path(args.save_screenshots_dir)
            if not self.dir.is_absolute():
                self.dir = ROOT / self.dir
            self.dir.mkdir(parents=True, exist_ok=True)

    def maybe_save(self, state: RC7State, force: bool = False) -> None:
        if not self.enabled:
            return
        if cv2 is None or np is None:
            if not self.warned_unavailable:
                print("RC7_SCREENSHOT_WARNING reason=cv2_or_numpy_unavailable")
                self.warned_unavailable = True
            return
        if not force and not self._due(state.elapsed_s):
            return
        path = self._path(state)
        try:
            canvas = _render(state, self.colors)
            ok = cv2.imwrite(str(path), canvas)
            if ok:
                self.saved += 1
                self.last_elapsed = state.elapsed_s
                print(f"RC7_SCREENSHOT_SAVED path={path}")
            else:
                print(f"RC7_SCREENSHOT_WARNING path={path} reason=imwrite_failed")
        except Exception as exc:
            print(f"RC7_SCREENSHOT_WARNING path={path} reason={exc}")

    def summary(self) -> None:
        if self.enabled:
            print(f"RC7_SCREENSHOT_SUMMARY saved={self.saved} dir={self.dir}")

    def _due(self, elapsed_s: float) -> bool:
        if self.last_elapsed is None:
            return True
        if self.interval <= 0:
            return False
        return elapsed_s - self.last_elapsed >= self.interval

    def _path(self, state: RC7State) -> Path:
        assert self.dir is not None
        page = str(state.page or "overview").replace("/", "_")
        mode = str(state.mode or "live").lower()
        elapsed_ms = max(0, int(round(state.elapsed_s * 1000.0)))
        return self.dir / f"rc7_{mode}_{page}_{self.saved + 1:06d}_{elapsed_ms:06d}.png"


def main() -> int:
    args = _parse_args()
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
    colors = theme(args.theme)
    show_window = _show_window(args)
    if args.mode == "replay":
        return _run_replay(args, state, colors, show_window)
    return _run_live(args, state, colors, show_window)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="VisionGuard RC7 Multi-View Operator Console")
    parser.add_argument("--mode", choices=("live", "replay"), default="live")
    parser.add_argument("--replay-csv", default="")
    parser.add_argument("--page", choices=PAGES, default="overview")
    parser.add_argument("--ui-mode", choices=("compact", "full", "debug"), default="full")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--seconds", type=float, default=0.0)
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--display-scale", type=float, default=0.8)
    parser.add_argument("--window-width", type=int, default=1280)
    parser.add_argument("--window-height", type=int, default=720)
    parser.add_argument("--theme", choices=("dark", "high-contrast"), default="dark")
    parser.add_argument("--run-health-at-start", action="store_true")
    parser.add_argument("--save-screenshots-dir", default="")
    parser.add_argument("--screenshot-every-sec", type=float, default=0.0)
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default=DEFAULT_LIDAR_PORT)
    parser.add_argument("--lidar-baud", type=int, default=230400)
    parser.add_argument("--h30-port", default=DEFAULT_H30_YIS_PORT)
    parser.add_argument("--h30-baud", type=int, default=DEFAULT_H30_YIS_BAUD)
    parser.add_argument("--g60-port", default=DEFAULT_G60_PORT)
    parser.add_argument("--g60-baud", type=int, default=DEFAULT_G60_BAUD)
    parser.add_argument("--enable-h30-ui", action="store_true")
    parser.add_argument("--enable-h30-record", action="store_true")
    parser.add_argument("--enable-h30-shadow-risk", action="store_true")
    parser.add_argument("--enable-h30-fusion", action="store_true")
    parser.add_argument("--enable-g60-ui", action="store_true")
    parser.add_argument("--enable-g60-record", action="store_true")
    parser.add_argument("--enable-g60-shadow-context", action="store_true")
    parser.add_argument("--enable-g60-fusion", action="store_true")
    parser.add_argument("--enable-lidar", action="store_true")
    parser.add_argument("--enable-cameras", action="store_true")
    parser.add_argument("--enable-yolo", action="store_true")
    parser.add_argument("--yolo-mode", choices=("off", "mock", "real", "auto"), default="off")
    parser.add_argument("--yolo-device", choices=("CPU", "GPU", "NPU", "AUTO"), default="CPU")
    parser.add_argument("--prefer-int8", action="store_true")
    parser.add_argument("--yolo-cameras", default="front")
    parser.add_argument("--class-profile", default="riding")
    parser.add_argument("--record-dir", default="recordings/rc7")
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


def _run_replay(args: argparse.Namespace, state: RC7State, colors: dict[str, tuple[int, int, int]], show_window: bool) -> int:
    screenshots = ScreenshotExporter(args, colors)
    csv_path = Path(args.replay_csv)
    if not csv_path.is_absolute():
        csv_path = ROOT / csv_path
    rows = _read_csv(csv_path)
    state.latest_csv = str(csv_path)
    state.replay_csv = str(csv_path)
    print(f"mode=REPLAY replay_csv={csv_path} rows={len(rows)} page={state.page} headless={not show_window}")
    if not rows:
        return 1
    start_ts = _float(rows[0].get("timestamp_s")) or 0.0
    wall_start = time.monotonic()
    printed_sec = -1
    page_index = PAGES.index(state.page)
    paused = False
    try:
        while True:
            for row in rows:
                _state_from_row(state, row)
                state.page = PAGES[page_index]
                ts = _float(row.get("timestamp_s")) or start_ts
                state.elapsed_s = max(0.0, ts - start_ts)
                if args.seconds > 0 and state.elapsed_s >= args.seconds:
                    print("RC7_REPLAY_DONE")
                    return 0
                target = wall_start + state.elapsed_s / max(0.01, args.speed)
                if target > time.monotonic():
                    time.sleep(min(0.1, target - time.monotonic()))
                sec = int(state.elapsed_s)
                if sec != printed_sec:
                    printed_sec = sec
                    print(_summary_line(state))
                screenshots.maybe_save(state)
                if show_window:
                    canvas = _render(state, colors)
                    cv2.imshow(WINDOW_NAME, _scale(canvas, args.display_scale))
                    key = cv2.waitKey(1) & 0xFF
                    if key in (ord("q"), ord("Q"), 27):
                        cv2.destroyAllWindows()
                        return 0
                    if key in (9,):
                        page_index = (page_index + 1) % len(PAGES)
                    elif key in (ord("b"),):
                        page_index = (page_index - 1) % len(PAGES)
                    elif key in (ord("p"),):
                        paused = not paused
                        state.paused = paused
                    elif key in (ord("r"),):
                        state.event_markers += 1
                        print(f"EVENT_MARKER replay elapsed={state.elapsed_s:.1f}s count={state.event_markers}")
                    elif key in _PAGE_KEYS:
                        page_index = _PAGE_KEYS[key]
                    while paused:
                        key = cv2.waitKey(50) & 0xFF
                        if key in (ord("p"), ord("q"), 27):
                            paused = False
                            state.paused = False
                            if key in (ord("q"), 27):
                                cv2.destroyAllWindows()
                                return 0
            print("RC7_REPLAY_DONE")
            return 0
    finally:
        screenshots.summary()


def _run_live(args: argparse.Namespace, state: RC7State, colors: dict[str, tuple[int, int, int]], show_window: bool) -> int:
    base_hud = _load_base_hud()
    recorder = Recorder(args)
    screenshots = ScreenshotExporter(args, colors)
    state.record_enabled = recorder.enabled
    state.record_path = str(recorder.path or "")
    cameras = _open_cameras(args, state) if args.enable_cameras else {}
    lidar = _open_lidar(args, state) if args.enable_lidar else None
    h30 = _open_h30(args, state) if (args.enable_h30_ui or args.enable_h30_record or args.enable_h30_shadow_risk or args.enable_h30_fusion) else None
    g60 = _open_g60(args, state) if (args.enable_g60_ui or args.enable_g60_record or args.enable_g60_shadow_context or args.enable_g60_fusion) else None
    h30_eval = H30PoseRiskEvaluator(25.0, 45.0, 0.5)
    point_history: deque[tuple[float, LidarPoint]] = deque(maxlen=20000)
    state.health_messages = ["G60_NO_FIX indoor is INFO/WARN, not FAIL", "LiDAR close return can be indoor environment"]
    print(f"mode=LIVE page={state.page} H30_SERIAL_OPENED={state.h30_serial_opened} G60_SERIAL_OPENED={state.g60_serial_opened} alerts_off=True")
    start = time.monotonic()
    last_print = -1
    page_index = PAGES.index(state.page)
    try:
        while True:
            now = time.monotonic()
            state.elapsed_s = now - start
            if args.seconds > 0 and state.elapsed_s >= args.seconds:
                break
            _read_cameras(cameras, state)
            _read_lidar(base_hud, lidar, point_history, state) if lidar is not None else None
            _read_h30(h30, h30_eval, args, state) if h30 is not None else None
            _read_g60(g60, args, state) if g60 is not None else None
            _update_fusion(args, state)
            recorder.write(state)
            sec = int(state.elapsed_s)
            if sec != last_print:
                last_print = sec
                print(_summary_line(state))
            screenshots.maybe_save(state)
            if show_window:
                canvas = _render(state, colors)
                cv2.imshow(WINDOW_NAME, _scale(canvas, args.display_scale))
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    break
                if key == 9:
                    page_index = (page_index + 1) % len(PAGES)
                    state.page = PAGES[page_index]
                elif key == ord("b"):
                    page_index = (page_index - 1) % len(PAGES)
                    state.page = PAGES[page_index]
                elif key == ord("d"):
                    state.ui_mode = "debug" if state.ui_mode != "debug" else args.ui_mode
                elif key == ord("r"):
                    state.event_markers += 1
                    print(f"EVENT_MARKER live elapsed={state.elapsed_s:.1f}s count={state.event_markers}")
                elif key in _PAGE_KEYS:
                    page_index = _PAGE_KEYS[key]
                    state.page = PAGES[page_index]
    finally:
        recorder.close()
        _close_all(cameras, lidar, h30, g60)
        if show_window:
            cv2.destroyAllWindows()
        screenshots.summary()
    print(f"RC7_LIVE_DONE main_flow_ok={state.main_flow_ok} samples_recorded={state.samples_recorded} record_path={state.record_path} lidar_packets={state.lidar_packets} lidar_points={state.lidar_points_total}")
    return 0


def _load_base_hud() -> Any:
    spec = importlib.util.spec_from_file_location("visionguard_base_hud", BASE_HUD_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load base HUD")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _open_cameras(args: argparse.Namespace, state: RC7State) -> dict[str, Any]:
    if cv2 is None:
        state.health_messages.append("cv2 unavailable; cameras off")
        return {}
    devices = {"front_main": args.front, "rear_left": args.left, "rear_right": args.right}
    out = {}
    state.cameras_enabled = True
    for name, path in devices.items():
        cap = cv2.VideoCapture(path)
        state.camera_open[name] = bool(cap.isOpened())
        state.camera_fps[name] = 0.0
        if cap.isOpened():
            out[name] = {"cap": cap, "frames": 0, "last": time.monotonic()}
        else:
            cap.release()
    return out


def _read_cameras(cameras: dict[str, Any], state: RC7State) -> None:
    now = time.monotonic()
    for name, item in cameras.items():
        ok, _frame = item["cap"].read()
        if ok:
            item["frames"] += 1
            state.camera_frames[name] = _frame
        dt = now - item["last"]
        if dt >= 1.0:
            state.camera_fps[name] = item["frames"] / dt
            item["frames"] = 0
            item["last"] = now


def _open_lidar(args: argparse.Namespace, state: RC7State) -> TMiniPlusLidar | None:
    lidar = TMiniPlusLidar(port=args.lidar_port, baud=args.lidar_baud, mode="real", timeout=0.02, max_distance_m=12.0, history_size=1)
    try:
        lidar.open()
        state.lidar_status = "OK"
        return lidar
    except Exception as exc:
        state.lidar_status = "UNAVAILABLE"
        state.health_messages.append(f"LiDAR open failed: {exc}")
        return None


def _read_lidar(base_hud: Any, lidar: TMiniPlusLidar, point_history: deque[tuple[float, LidarPoint]], state: RC7State) -> None:
    try:
        scan = lidar.read_scan()
        now = time.monotonic()
        for p in scan.points:
            if getattr(p, "valid", True):
                point_history.append((now, p))
        while point_history and now - point_history[0][0] > 1.5:
            point_history.popleft()
        points = [p for _, p in point_history]
        summary = lidar.summarize_scan(scan) if scan.points else None
        state.lidar_points = points
        state.lidar_packets = lidar.packets_received
        state.lidar_points_total = lidar.points_received
        state.lidar_bytes = lidar.bytes_received
        state.lidar_summary = {
            "nearest_mm": _mm(summary.nearest_distance_m if summary else None),
            "front_mm": _mm(summary.front_min_m if summary else None),
            "left_mm": _mm(summary.left_min_m if summary else None),
            "right_mm": _mm(summary.right_min_m if summary else None),
            "back_mm": _mm(summary.rear_min_m if summary else None),
        }
        nearest = state.lidar_summary.get("nearest_mm")
        if nearest is None:
            state.lidar_status = "UNKNOWN"
            state.base_risk_status = "UNKNOWN"
            state.note = "LiDAR waiting"
        elif nearest <= 500:
            state.lidar_status = "DANGER"
            state.base_risk_status = "DANGER"
            state.note = f"LiDAR close obstacle {nearest:.0f} mm"
        elif nearest <= 1000:
            state.lidar_status = "WARNING"
            state.base_risk_status = "WARNING"
            state.note = f"LiDAR warning range {nearest:.0f} mm"
        else:
            state.lidar_status = "OK"
            state.base_risk_status = "OK"
            state.note = f"LiDAR clear {nearest:.0f} mm"
    except Exception as exc:
        state.lidar_status = "UNAVAILABLE"
        state.health_messages.append(f"LiDAR read failed: {exc}")


def _open_h30(args: argparse.Namespace, state: RC7State) -> H30PoseAdapter | None:
    try:
        adapter = H30PoseAdapter(port=args.h30_port, baud=args.h30_baud, timeout=0.01)
        adapter.open(); time.sleep(0.2); adapter.reset_input_buffer()
        state.h30_serial_opened = True
        state.h30_status = "H30_OK"
        return adapter
    except Exception as exc:
        state.h30_status = "UNAVAILABLE"
        state.health_messages.append(f"H30 open failed: {exc}")
        return None


def _read_h30(adapter: H30PoseAdapter, evaluator: H30PoseRiskEvaluator, args: argparse.Namespace, state: RC7State) -> None:
    try:
        frames = adapter.reader.read_frames(1, timeout_s=0.02, chunk_size=67)
        if not frames:
            return
        pose = pose_from_frame(frames[-1])
        state.h30_frames += 1
        if pose.valid:
            state.h30_valid_frames += 1
            state.h30_status = "H30_OK"
        else:
            state.h30_status = "INVALID"
        state.h30_valid_rate = state.h30_valid_frames / state.h30_frames if state.h30_frames else 0.0
        state.h30_pitch, state.h30_roll, state.h30_yaw = pose.pitch_deg, pose.roll_deg, pose.yaw_deg
        state.h30_accel_norm, state.h30_quat_norm = pose.accel_norm, pose.quat_norm
        state.h30_pitch_history.append(pose.pitch_deg); state.h30_roll_history.append(pose.roll_deg); state.h30_yaw_history.append(pose.yaw_deg)
        state.h30_pitch_history = state.h30_pitch_history[-600:]; state.h30_roll_history = state.h30_roll_history[-600:]; state.h30_yaw_history = state.h30_yaw_history[-600:]
        risk = evaluator.evaluate(pitch_deg=pose.pitch_deg, roll_deg=pose.roll_deg, yaw_deg=pose.yaw_deg, valid=pose.valid, accel_norm=pose.accel_norm, quat_norm=pose.quat_norm, timestamp_s=pose.timestamp, fusion_allowed=args.enable_h30_fusion, alert_allowed=False)
        state._h30_risk = risk
        state.h30_pose_status = risk.h30_pose_status
        state.h30_pose_score = risk.h30_pose_score
    except Exception as exc:
        state.h30_status = "UNAVAILABLE"
        state.health_messages.append(f"H30 read failed: {exc}")


def _open_g60(args: argparse.Namespace, state: RC7State) -> G60Adapter | None:
    try:
        adapter = G60Adapter(port=args.g60_port, baud=args.g60_baud, timeout=0.05)
        adapter.open()
        state.g60_serial_opened = True
        state.g60_status = "G60_WAITING"
        return adapter
    except Exception as exc:
        state.g60_status = "UNAVAILABLE"
        state.health_messages.append(f"G60 open failed: {exc}")
        return None


def _read_g60(adapter: G60Adapter, args: argparse.Namespace, state: RC7State) -> None:
    try:
        gs = adapter.read_state(max_lines=16)
        state.g60_status = gs.status_text
        state.g60_fix_valid = bool(gs.fix_valid)
        state.g60_fix_quality = gs.fix_quality
        state.g60_rmc_status = gs.rmc_status
        state.g60_latitude = gs.latitude_deg
        state.g60_longitude = gs.longitude_deg
        state.g60_altitude = gs.altitude_m
        state.g60_speed_mps = gs.speed_mps
        state.g60_speed_kmh = float(gs.speed_mps) * 3.6 if gs.speed_mps is not None else None
        state.g60_course = gs.course_deg
        state.g60_num_satellites = gs.num_satellites
        state.g60_satellites_in_view = gs.satellites_in_view
        state.g60_hdop, state.g60_pdop, state.g60_vdop = gs.hdop, gs.pdop, gs.vdop
        state.g60_antenna_status = gs.antenna_status
        if gs.fix_valid:
            state.g60_fix_valid_samples += 1
            _update_track(state, gs.latitude_deg, gs.longitude_deg, gs.speed_mps)
        ctx = evaluate_g60_context(gs, enable_g60_context=True, enable_g60_fusion=args.enable_g60_fusion, enable_g60_alerts=False)
        state._g60_context = ctx
        state.g60_context_status = ctx.g60_context_status
        state.g60_context_score = ctx.g60_context_score
    except Exception as exc:
        state.g60_status = "UNAVAILABLE"
        state.health_messages.append(f"G60 read failed: {exc}")


def _update_track(state: RC7State, lat: float | None, lon: float | None, speed: float | None) -> None:
    if lat is None or lon is None:
        return
    if state.g60_origin is None:
        state.g60_origin = (lat, lon)
    lat0, lon0 = state.g60_origin
    north = (lat - lat0) * 111_320.0
    east = (lon - lon0) * 111_320.0 * math.cos(math.radians(lat0))
    if state.g60_track:
        pe, pn = state.g60_track[-1]
        state.g60_distance_m += math.hypot(east - pe, north - pn)
    state.g60_track.append((east, north))
    state.g60_track = state.g60_track[-1000:]
    if speed is not None:
        state.g60_max_speed_mps = max(state.g60_max_speed_mps, float(speed))


def _update_fusion(args: argparse.Namespace, state: RC7State) -> None:
    fusion = fuse_rc6(base_risk_status=state.base_risk_status, h30_pose_result=getattr(state, "_h30_risk", None), g60_context_result=getattr(state, "_g60_context", None), enable_h30_fusion=args.enable_h30_fusion, enable_g60_context=(args.enable_g60_ui or args.enable_g60_record or args.enable_g60_shadow_context or args.enable_g60_fusion), enable_g60_fusion=args.enable_g60_fusion, enable_alerts=False)
    state.base_risk_score = fusion.base_risk_score
    state.final_risk_status = fusion.final_risk_status if (args.enable_h30_fusion or args.enable_g60_fusion) else state.base_risk_status
    state.final_risk_score = fusion.final_risk_score if (args.enable_h30_fusion or args.enable_g60_fusion) else fusion.base_risk_score
    state.risk_sources = fusion.risk_sources


def _render(state: RC7State, colors: dict[str, tuple[int, int, int]]) -> Any:
    canvas = np.zeros((state.window_height, state.window_width, 3), dtype=np.uint8)
    canvas[:] = colors["bg"]
    draw_header(canvas, "VisionGuard RC7", state.page, state.elapsed_s, state.base_risk_status, state.final_risk_status, "REC ON" if state.record_enabled else "REC OFF", state.mode, colors)
    render_page(canvas, state, state.page, colors)
    draw_footer(canvas, colors)
    return canvas


def _summary_line(state: RC7State) -> str:
    page = state.page
    common = f"mode={state.mode.upper()} page={page} elapsed={state.elapsed_s:.1f}s base={state.base_risk_status} final={state.final_risk_status} sources={'+'.join(state.risk_sources)}"
    if page == "lidar":
        return f"{common} nearest={state.lidar_summary.get('nearest_mm')} packets={state.lidar_packets} points={state.lidar_points_total} status={state.lidar_status}"
    if page == "h30":
        return f"{common} H30={state.h30_status} pitch={state.h30_pitch} roll={state.h30_roll} yaw={state.h30_yaw} valid_rate={state.h30_valid_rate:.3f} yaw_display_only=True"
    if page == "g60":
        return f"{common} G60={state.g60_status} fix={state.g60_fix_valid} sats={state.g60_num_satellites} antenna={state.g60_antenna_status} no_fix_no_risk=True course_display_only=True"
    if page == "fusion":
        return f"{common} h30={state.h30_pose_status}/{state.h30_pose_score:.2f} g60={state.g60_context_status}/{state.g60_context_score:.2f} alerts_off=True"
    if page == "recording":
        return f"{common} record={state.record_enabled} path={state.record_path} samples={state.samples_recorded} replay={state.replay_csv}"
    if page == "health":
        return f"{common} cameras={state.cameras_enabled} lidar={state.lidar_status} h30={state.h30_status} g60={state.g60_status} warnings={len(state.health_messages)}"
    if page == "cameras":
        return f"{common} cameras={state.camera_open} yolo={state.yolo_mode} detections={state.yolo_detections_count}"
    return f"{common} LiDAR={state.lidar_status} H30={state.h30_status} G60={state.g60_status} record={state.record_enabled} main_flow_ok={state.main_flow_ok} G60_NO_FIX_NO_RISK=True H30_YAW_DISPLAY_ONLY=True G60_COURSE_DISPLAY_ONLY=True ALERTS_OFF=True"


def _state_from_row(state: RC7State, row: dict[str, str]) -> None:
    state.base_risk_status = row.get("base_risk_status", "UNKNOWN") or "UNKNOWN"
    state.final_risk_status = row.get("final_risk_status", state.base_risk_status) or state.base_risk_status
    state.base_risk_score = _float(row.get("base_risk_score")) or 0.0
    state.final_risk_score = _float(row.get("final_risk_score")) or 0.0
    state.risk_sources = [s for s in row.get("risk_sources", "").split("+") if s]
    state.lidar_summary = {"nearest_mm": _float(row.get("lidar_nearest_mm")), "front_mm": _float(row.get("lidar_front_mm")), "left_mm": _float(row.get("lidar_left_mm")), "right_mm": _float(row.get("lidar_right_mm")), "back_mm": _float(row.get("lidar_back_mm"))}
    state.lidar_packets = int(_float(row.get("lidar_packets")) or 0)
    state.lidar_points_total = int(_float(row.get("lidar_points")) or 0)
    state.lidar_status = state.base_risk_status
    state.h30_status = "H30_OK" if str(row.get("h30_valid", "")).lower() == "true" else "INVALID"
    state.h30_pitch = _float(row.get("h30_pitch_deg")); state.h30_roll = _float(row.get("h30_roll_deg")); state.h30_yaw = _float(row.get("h30_yaw_deg"))
    state.h30_accel_norm = _float(row.get("h30_accel_norm")); state.h30_quat_norm = _float(row.get("h30_quat_norm"))
    state.h30_pitch_history.append(state.h30_pitch); state.h30_roll_history.append(state.h30_roll); state.h30_yaw_history.append(state.h30_yaw)
    state.h30_pitch_history = state.h30_pitch_history[-600:]; state.h30_roll_history = state.h30_roll_history[-600:]; state.h30_yaw_history = state.h30_yaw_history[-600:]
    state.h30_pose_status = row.get("h30_pose_status", "") or "n/a"; state.h30_pose_score = _float(row.get("h30_pose_score")) or 0.0
    state.g60_status = row.get("g60_status", "") or row.get("g60_context_status", "") or "n/a"
    state.g60_fix_valid = str(row.get("g60_fix_valid", "")).lower() == "true"
    state.g60_fix_quality = row.get("g60_fix_quality", "")
    state.g60_rmc_status = row.get("g60_rmc_status", "")
    state.g60_latitude = row.get("g60_latitude_deg", ""); state.g60_longitude = row.get("g60_longitude_deg", "")
    state.g60_altitude = row.get("g60_altitude_m", ""); state.g60_speed_mps = row.get("g60_speed_mps", ""); state.g60_course = row.get("g60_course_deg", "")
    state.g60_num_satellites = row.get("g60_num_satellites", ""); state.g60_satellites_in_view = row.get("g60_satellites_in_view", "")
    state.g60_hdop = row.get("g60_hdop", ""); state.g60_pdop = row.get("g60_pdop", ""); state.g60_vdop = row.get("g60_vdop", "")
    state.g60_antenna_status = row.get("g60_antenna_status", "")
    state.g60_context_status = row.get("g60_context_status", "") or "n/a"; state.g60_context_score = _float(row.get("g60_context_score")) or 0.0
    state.record_enabled = False


def _record_fields() -> list[str]:
    return ["timestamp_s", "base_risk_status", "base_risk_score", "final_risk_status", "final_risk_score", "risk_sources", "h30_valid", "h30_pitch_deg", "h30_roll_deg", "h30_yaw_deg", "h30_accel_norm", "h30_quat_norm", "h30_pose_status", "h30_pose_score", "g60_status", "g60_fix_valid", "g60_fix_quality", "g60_rmc_status", "g60_latitude_deg", "g60_longitude_deg", "g60_altitude_m", "g60_speed_mps", "g60_course_deg", "g60_num_satellites", "g60_satellites_in_view", "g60_hdop", "g60_pdop", "g60_vdop", "g60_antenna_status", "g60_context_status", "g60_context_score", "lidar_nearest_mm", "lidar_front_mm", "lidar_left_mm", "lidar_right_mm", "lidar_back_mm", "lidar_packets", "lidar_points"]


def _state_field(state: RC7State, field: str) -> Any:
    mapping = {
        "timestamp_s": f"{time.time():.6f}", "base_risk_status": state.base_risk_status, "base_risk_score": state.base_risk_score, "final_risk_status": state.final_risk_status, "final_risk_score": state.final_risk_score, "risk_sources": "+".join(state.risk_sources), "h30_valid": state.h30_status == "H30_OK", "h30_pitch_deg": state.h30_pitch, "h30_roll_deg": state.h30_roll, "h30_yaw_deg": state.h30_yaw, "h30_accel_norm": state.h30_accel_norm, "h30_quat_norm": state.h30_quat_norm, "h30_pose_status": state.h30_pose_status, "h30_pose_score": state.h30_pose_score, "g60_status": state.g60_status, "g60_fix_valid": state.g60_fix_valid, "g60_fix_quality": state.g60_fix_quality, "g60_rmc_status": state.g60_rmc_status, "g60_latitude_deg": state.g60_latitude, "g60_longitude_deg": state.g60_longitude, "g60_altitude_m": state.g60_altitude, "g60_speed_mps": state.g60_speed_mps, "g60_course_deg": state.g60_course, "g60_num_satellites": state.g60_num_satellites, "g60_satellites_in_view": state.g60_satellites_in_view, "g60_hdop": state.g60_hdop, "g60_pdop": state.g60_pdop, "g60_vdop": state.g60_vdop, "g60_antenna_status": state.g60_antenna_status, "g60_context_status": state.g60_context_status, "g60_context_score": state.g60_context_score, "lidar_nearest_mm": state.lidar_summary.get("nearest_mm"), "lidar_front_mm": state.lidar_summary.get("front_mm"), "lidar_left_mm": state.lidar_summary.get("left_mm"), "lidar_right_mm": state.lidar_summary.get("right_mm"), "lidar_back_mm": state.lidar_summary.get("back_mm"), "lidar_packets": state.lidar_packets, "lidar_points": state.lidar_points_total,
    }
    return mapping.get(field, "")


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def _scale(canvas: Any, scale: float) -> Any:
    if scale == 1.0:
        return canvas
    return cv2.resize(canvas, None, fx=scale, fy=scale)


def _mm(value_m: float | None) -> float | None:
    return None if value_m is None else round(float(value_m) * 1000.0, 1)


def _float(value: Any) -> float | None:
    try:
        if value in (None, ""):
            return None
        return float(value)
    except Exception:
        return None


def _close_all(cameras: dict[str, Any], lidar: Any, h30: Any, g60: Any) -> None:
    for item in cameras.values():
        try: item["cap"].release()
        except Exception: pass
    if lidar is not None:
        try: lidar.close()
        except Exception: pass
    if h30 is not None:
        try: h30.close()
        except Exception: pass
    if g60 is not None:
        try: g60.close()
        except Exception: pass


_PAGE_KEYS = {ord("1"): 0, ord("2"): 1, ord("3"): 2, ord("4"): 3, ord("5"): 4, ord("6"): 5, ord("7"): 6, ord("8"): 7}

if __name__ == "__main__":
    raise SystemExit(main())
