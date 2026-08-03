#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import logging
import math
import os
import sys
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cv2
import numpy as np

from visionguard.fusion.risk_fusion_v2 import LidarDistanceSmoother, LidarDistances, RiskFusionV2, RiskStateV2
from visionguard.fusion.ttc_estimator import TTCEstimator, TTCState
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.lidar.types import LidarPoint, LidarSectorSummary
from visionguard.perception.class_filter import ClassFilter, DEFAULT_BLOCKED, DEFAULT_HIGH_RISK, DEFAULT_MEDIUM_RISK
from visionguard.perception.detection_tracker import DetectionTracker
from visionguard.perception.detection_types import FilteredDetections, TrackedDetection
from visionguard.types import Detection
from visionguard.ui.operator_theme import CLASS_COLOR, COLORS, STATUS_COLOR
from visionguard.ui.operator_widgets import fill_panel, panel_border, put_text, wrap_text

LOGGER = logging.getLogger("visionguard_operator_console_v2")
BASE = None

FOURCC = "MJPG"
DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
DEFAULT_FPS = 30
WINDOW_NAME = "VisionGuard Operator Console V2"
MAX_RADAR_M = 3.0
POINT_HISTORY_S = 0.55
MAX_DETECTIONS_PER_CAMERA = 20
CAMERA_ORDER = ("front", "left", "right")
CAMERA_LABELS = {"front": "FRONT MAIN", "left": "REAR LEFT", "right": "REAR RIGHT"}
CAMERA_SECTORS = {"front": "FRONT", "left": "LEFT", "right": "RIGHT"}


@dataclass(frozen=True)
class DrawMeta:
    src_w: int
    src_h: int
    scale: float
    draw_x: int
    draw_y: int
    draw_w: int
    draw_h: int


class DemoRecorder:
    def __init__(self, args: argparse.Namespace) -> None:
        self.enabled = bool(args.record)
        self.path = Path(args.record_path)
        if not self.path.is_absolute():
            self.path = ROOT / self.path
        self.fps = max(1.0, float(args.record_fps))
        self.scale = max(0.1, float(args.record_scale))
        self.max_seconds = max(0.0, float(args.record_max_seconds))
        self.writer: cv2.VideoWriter | None = None
        self.active = False
        self.frames = 0
        self.error = ""

    def write(self, canvas: np.ndarray, elapsed_s: float) -> None:
        if not self.enabled:
            return
        if self.max_seconds > 0 and elapsed_s > self.max_seconds:
            self.release()
            return
        frame = self._scaled(canvas)
        if self.writer is None:
            self._open(frame.shape[1], frame.shape[0])
        if self.writer is None:
            return
        self.writer.write(frame)
        self.frames += 1

    def release(self) -> None:
        if self.writer is not None:
            try:
                self.writer.release()
            except Exception as exc:
                LOGGER.debug("Ignoring recorder release error: %s", exc)
        self.writer = None
        self.active = False

    def _scaled(self, canvas: np.ndarray) -> np.ndarray:
        if abs(self.scale - 1.0) <= 1e-3:
            return canvas
        h, w = canvas.shape[:2]
        size = (max(1, int(round(w * self.scale))), max(1, int(round(h * self.scale))))
        return cv2.resize(canvas, size, interpolation=cv2.INTER_AREA)

    def _open(self, width: int, height: int) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for codec in ("mp4v", "XVID", "MJPG"):
            fourcc = cv2.VideoWriter_fourcc(*codec)
            writer = cv2.VideoWriter(str(self.path), fourcc, self.fps, (width, height))
            if writer.isOpened():
                self.writer = writer
                self.active = True
                LOGGER.info("Recording enabled: path=%s codec=%s size=%dx%d fps=%.1f", self.path, codec, width, height, self.fps)
                return
            writer.release()
        self.error = f"Unable to open VideoWriter for {self.path}"
        LOGGER.warning(self.error)


def main() -> int:
    global BASE
    BASE = _load_base_console()
    parser = _build_parser()
    args = parser.parse_args()
    BASE._setup_logging()

    show_window = not args.headless
    if show_window and not BASE._has_display():
        LOGGER.warning("No DISPLAY/WAYLAND_DISPLAY detected. Falling back to headless mode to avoid OpenCV window crashes.")
        show_window = False

    class_filter = ClassFilter(
        profile=args.class_profile,
        safe_classes=args.safe_classes,
        medium_classes=args.medium_classes,
        blocked_classes=args.blocked_classes,
        default_conf=args.yolo_conf,
    )
    enabled_cameras = BASE._parse_yolo_cameras(args.yolo_cameras)
    yolo = BASE._initialize_yolo(args, enabled_cameras)
    if args.yolo_mode == "real" and yolo.active_mode != "real":
        LOGGER.error("YOLO real mode failed: %s", yolo.load_error or "model unavailable")
        return 1

    cameras = {
        "front": BASE.CameraRuntime("front", "FRONT_MAIN", args.front),
        "left": BASE.CameraRuntime("left", "REAR_LEFT", args.left),
        "right": BASE.CameraRuntime("right", "REAR_RIGHT", args.right),
    }
    lidar_runtime = BASE.LidarRuntime(
        lidar=TMiniPlusLidar(
            port=args.lidar_port,
            baud=args.lidar_baud,
            mode="real",
            timeout=0.02,
            scenario="clear_room",
            angle_offset_deg=args.angle_offset_deg,
            max_distance_m=12.0,
            smoothing_alpha=None,
            history_size=1,
        )
    )
    trackers = {
        key: DetectionTracker(
            camera_key=key,
            class_filter=class_filter,
            min_hits=args.min_track_hits if args.temporal_filter else 1,
            timeout_s=args.track_timeout_sec,
        )
        for key in CAMERA_ORDER
    }
    lidar_smoother = LidarDistanceSmoother(alpha=args.distance_smoothing)
    ttc_estimator = TTCEstimator(history_sec=3.0, min_points=3, min_speed_mm_s=50.0)
    risk_fusion = RiskFusionV2(
        high_risk_classes=class_filter.high_risk,
        medium_risk_classes=class_filter.medium_risk,
        warn_mm=args.warn_mm,
        danger_mm=args.danger_mm,
        critical_mm=args.critical_mm,
        ttc_warning_sec=args.ttc_warning_sec,
        ttc_danger_sec=args.ttc_danger_sec,
        sector_filter=args.sector_filter,
    )
    recorder = DemoRecorder(args)
    point_history: deque[tuple[float, LidarPoint]] = deque(maxlen=20000)
    summary = BASE._empty_summary(args.angle_offset_deg)
    lidar_state = LidarDistances()
    ttc_info: dict[str, TTCState] = {}
    raw_detections: dict[str, list[Detection]] = {key: [] for key in CAMERA_ORDER}
    filter_results: dict[str, FilteredDetections] = {key: FilteredDetections() for key in CAMERA_ORDER}
    tracks: dict[str, list[TrackedDetection]] = {key: [] for key in CAMERA_ORDER}
    stable_tracks: dict[str, list[TrackedDetection]] = {key: [] for key in CAMERA_ORDER}
    risk = RiskStateV2()
    last_canvas: np.ndarray | None = None
    yolo.last_scheduled_camera = "none"

    BASE._start_yolo_worker(yolo)
    LOGGER.info(
        "VisionGuard Operator Console V2 start: front=%s left=%s right=%s lidar=%s baud=%d camera=%dx%d@%d %s canvas=%dx%d scale=%.2f headless=%s yolo=%s device=%s yolo_cameras=%s profile=%s model=%s",
        args.front,
        args.left,
        args.right,
        args.lidar_port,
        args.lidar_baud,
        args.width,
        args.height,
        args.fps,
        FOURCC,
        args.canvas_width,
        args.canvas_height,
        args.display_scale,
        not show_window,
        yolo.display_mode,
        yolo.device,
        ",".join(yolo.enabled_cameras) or "none",
        args.class_profile,
        yolo.model_path or "none",
    )

    start_s = time.monotonic()
    last_report_s = start_s
    last_packets_total = 0
    last_points_total = 0

    try:
        now_s = time.monotonic()
        for cam in cameras.values():
            BASE._try_open_camera(cam, args.width, args.height, args.fps, now_s)
        BASE._try_open_lidar(lidar_runtime, now_s)

        while True:
            now_s = time.monotonic()
            elapsed_s = now_s - start_s
            if args.seconds > 0 and elapsed_s >= args.seconds:
                break

            for cam in cameras.values():
                BASE._read_camera(cam, args.width, args.height, args.fps, now_s)

            _schedule_yolo_v2(yolo, cameras, args, now_s)
            BASE._read_lidar(lidar_runtime, point_history, args.min_distance_mm, now_s)
            BASE._prune_points(point_history, now_s)
            summary = BASE._summarize_points(lidar_runtime.lidar, point_history, args.angle_offset_deg)
            raw_detections = BASE._visible_detections_by_camera(yolo, now_s, args.detection_ttl_sec)
            filter_results, tracks, stable_tracks = _filter_and_track(
                raw_detections,
                cameras,
                trackers,
                class_filter,
                args,
                now_s,
            )
            lidar_state = lidar_smoother.update(_summary_to_mm(summary))
            ttc_info = ttc_estimator.update(lidar_state.sector_map, now_s) if args.ttc_enable else {}
            risk = risk_fusion.update(
                lidar=lidar_state,
                ttc_by_sector=ttc_info,
                stable_tracks=stable_tracks,
                filter_results=filter_results,
                now_s=now_s,
            )

            need_canvas = show_window or recorder.enabled or args.save_screenshot
            if need_canvas:
                last_canvas = render_console_v2(
                    cameras,
                    lidar_runtime,
                    point_history,
                    summary,
                    lidar_state,
                    ttc_info,
                    filter_results,
                    tracks,
                    stable_tracks,
                    risk,
                    yolo,
                    recorder,
                    args,
                    elapsed_s,
                )
                recorder.write(last_canvas, elapsed_s)
                if show_window:
                    cv2.imshow(WINDOW_NAME, BASE._scale_for_display(last_canvas, args.display_scale))
                    key = cv2.waitKey(1) & 0xFF
                    if key in (ord("q"), ord("Q"), 27):
                        LOGGER.info("OpenCV window requested exit")
                        break

            if now_s - last_report_s >= 1.0:
                dt = now_s - last_report_s
                for cam in cameras.values():
                    cam.fps = cam.frames_window / max(1e-6, dt)
                    cam.frames_window = 0
                with yolo.lock:
                    yolo.fps = yolo.inferences_window / max(1e-6, dt)
                    yolo.inferences_window = 0
                packets_total = lidar_runtime.lidar.packets_received
                points_total = lidar_runtime.lidar.points_received
                lidar_runtime.packets_window = packets_total - last_packets_total
                lidar_runtime.points_window = points_total - last_points_total
                last_packets_total = packets_total
                last_points_total = points_total
                _log_status(cameras, lidar_runtime, lidar_state, ttc_info, filter_results, tracks, stable_tracks, risk, yolo)
                last_report_s = now_s

    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    finally:
        elapsed_s = max(1e-6, time.monotonic() - start_s)
        recorder.release()
        if args.save_screenshot:
            if last_canvas is None:
                last_canvas = render_console_v2(
                    cameras,
                    lidar_runtime,
                    point_history,
                    summary,
                    lidar_state,
                    ttc_info,
                    filter_results,
                    tracks,
                    stable_tracks,
                    risk,
                    yolo,
                    recorder,
                    args,
                    elapsed_s,
                )
            _save_screenshot(last_canvas, args.screenshot_path)
        BASE._stop_yolo_worker(yolo)
        for cam in cameras.values():
            BASE._release_camera(cam)
        try:
            lidar_runtime.lidar.close()
        except Exception as exc:
            LOGGER.debug("Ignoring LiDAR close error: %s", exc)
        if show_window:
            try:
                cv2.destroyAllWindows()
            except Exception as exc:
                LOGGER.debug("Ignoring OpenCV cleanup error: %s", exc)

    LOGGER.info(
        "VisionGuard Operator Console V2 stopped: elapsed=%.1fs status=%s score=%d reason=%s action=%s avg_front_fps=%.1f avg_left_fps=%.1f avg_right_fps=%.1f yolo_fps=%.1f lidar_packets=%d lidar_points=%d blocked=%s record_frames=%d record_path=%s",
        elapsed_s,
        risk.status,
        risk.risk_score,
        risk.reason,
        risk.action,
        cameras["front"].frames_total / elapsed_s,
        cameras["left"].frames_total / elapsed_s,
        cameras["right"].frames_total / elapsed_s,
        yolo.fps,
        lidar_runtime.lidar.packets_received,
        lidar_runtime.lidar.points_received,
        _blocked_summary(filter_results),
        recorder.frames,
        recorder.path if recorder.enabled else "none",
    )
    return 0


def _load_base_console() -> Any:
    path = ROOT / "scripts" / "visionguard_operator_console.py"
    spec = importlib.util.spec_from_file_location("visionguard_operator_console_base", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load base operator console: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VisionGuard Operator Console V2: riding-focused perception, LiDAR fusion, TTC, recording.")
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default="/dev/ttyUSB0")
    parser.add_argument("--lidar-baud", "--baud", dest="lidar_baud", type=int, default=230400)
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS)
    parser.add_argument("--canvas-width", type=int, default=1600)
    parser.add_argument("--canvas-height", type=int, default=900)
    parser.add_argument("--display-scale", type=float, default=0.75)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--seconds", type=float, default=0.0)

    parser.add_argument("--min-distance-mm", type=float, default=250.0)
    parser.add_argument("--warn-mm", type=float, default=1000.0)
    parser.add_argument("--danger-mm", type=float, default=500.0)
    parser.add_argument("--critical-mm", type=float, default=350.0)
    parser.add_argument("--angle-offset-deg", type=float, default=0.0)

    parser.add_argument("--yolo-mode", choices=("off", "mock", "real", "auto"), default="auto")
    parser.add_argument("--yolo-device", choices=("CPU", "GPU", "NPU", "AUTO"), default="CPU")
    parser.add_argument("--yolo-model", default="")
    parser.add_argument("--yolo-conf", type=float, default=0.35)
    parser.add_argument("--yolo-iou", type=float, default=0.45)
    parser.add_argument("--yolo-imgsz", type=int, default=640)
    parser.add_argument("--yolo-cameras", default="front")
    parser.add_argument("--front-yolo-every-n", type=int, default=3)
    parser.add_argument("--rear-yolo-every-n", type=int, default=8)
    parser.add_argument("--max-yolo-fps", type=float, default=12.0)
    parser.add_argument("--detection-ttl-sec", type=float, default=1.2)

    parser.add_argument("--safe-classes", default=",".join(sorted(DEFAULT_HIGH_RISK)))
    parser.add_argument("--medium-classes", default=",".join(sorted(DEFAULT_MEDIUM_RISK)))
    parser.add_argument("--blocked-classes", default=",".join(sorted(DEFAULT_BLOCKED)))
    parser.add_argument("--show-blocked", action="store_true")
    parser.add_argument("--class-profile", choices=("riding", "indoor_debug", "all"), default="riding")
    parser.add_argument("--sector-filter", dest="sector_filter", action="store_true", default=True)
    parser.add_argument("--no-sector-filter", dest="sector_filter", action="store_false")
    parser.add_argument("--temporal-filter", dest="temporal_filter", action="store_true", default=True)
    parser.add_argument("--no-temporal-filter", dest="temporal_filter", action="store_false")
    parser.add_argument("--min-track-hits", type=int, default=2)
    parser.add_argument("--track-timeout-sec", type=float, default=1.0)
    parser.add_argument("--ttc-enable", dest="ttc_enable", action="store_true", default=True)
    parser.add_argument("--no-ttc-enable", dest="ttc_enable", action="store_false")
    parser.add_argument("--ttc-danger-sec", type=float, default=1.5)
    parser.add_argument("--ttc-warning-sec", type=float, default=3.0)
    parser.add_argument("--distance-smoothing", type=float, default=0.6)

    parser.add_argument("--record", action="store_true")
    parser.add_argument("--record-path", default="data/demo_recordings/visionguard_algorithm_v2.mp4")
    parser.add_argument("--record-fps", type=float, default=20.0)
    parser.add_argument("--record-scale", type=float, default=1.0)
    parser.add_argument("--save-screenshot", action="store_true")
    parser.add_argument("--screenshot-path", default="data/demo_recordings/visionguard_algorithm_v2.jpg")
    parser.add_argument("--record-max-seconds", type=float, default=0.0)

    parser.add_argument("--demo-title", default="VisionGuard | AI Helmet Operator Console")
    parser.add_argument("--demo-subtitle", default="OpenVINO + Three-Cam + LiDAR Risk Fusion")
    parser.add_argument("--demo-watermark", default="Intel Cup Demo")
    return parser


def _schedule_yolo_v2(runtime: Any, cameras: dict[str, Any], args: argparse.Namespace, now_s: float) -> None:
    runtime.last_scheduled_camera = "none"
    if runtime.active_mode == "off" or not runtime.enabled_cameras:
        return
    if now_s - runtime.last_submit_s < 1.0 / max(0.1, float(args.max_yolo_fps)):
        return

    selected: str | None = None
    for offset in range(len(runtime.enabled_cameras)):
        idx = (runtime.rr_index + offset) % len(runtime.enabled_cameras)
        key = runtime.enabled_cameras[idx]
        cam = cameras[key]
        state = runtime.camera_states[key]
        interval = max(1, int(args.front_yolo_every_n if key == "front" else args.rear_yolo_every_n))
        if cam.last_frame is None or cam.frames_total == state.last_submitted_frame:
            continue
        if state.last_submitted_frame >= 0 and cam.frames_total - state.last_submitted_frame < interval:
            continue
        if state.last_submitted_frame < 0 and cam.frames_total < interval:
            continue
        selected = key
        runtime.rr_index = (idx + 1) % len(runtime.enabled_cameras)
        break
    if selected is None:
        return

    cam = cameras[selected]
    state = runtime.camera_states[selected]
    state.last_submitted_frame = cam.frames_total
    runtime.last_submit_s = now_s
    runtime.last_scheduled_camera = selected

    if runtime.active_mode == "mock":
        detections = _mock_detections_v2(selected, cam.last_frame, now_s) if cam.last_frame is not None else []
        with runtime.lock:
            state.detections = detections[:MAX_DETECTIONS_PER_CAMERA]
            state.updated_s = now_s
            state.last_inference_ms = 0.0
            runtime.inferences_total += 1
            runtime.inferences_window += 1
            runtime.model_fps = 999.0
        return

    if runtime.active_mode == "real" and cam.last_frame is not None:
        with runtime.lock:
            if runtime.busy or runtime.pending_job is not None:
                runtime.last_scheduled_camera = "busy"
                return
            runtime.pending_job = BASE.YoloJob(selected, cam.last_frame.copy(), now_s)


def _mock_detections_v2(camera_key: str, frame: np.ndarray | None, now_s: float) -> list[Detection]:
    if frame is None:
        return []
    height, width = frame.shape[:2]
    t = now_s
    classes = {
        "front": ("person", "car"),
        "left": ("bicycle", "person"),
        "right": ("motorcycle", "car"),
    }.get(camera_key, ("person",))
    class_name = classes[int(t // 4) % len(classes)]
    cx_base = {"front": 0.48, "left": 0.42, "right": 0.58}.get(camera_key, 0.5)
    cx = width * (cx_base + 0.12 * math.sin(t * 0.7))
    cy = height * (0.55 + 0.04 * math.sin(t * 0.5))
    box_w = width * (0.12 if class_name in {"person", "bicycle", "motorcycle"} else 0.18)
    box_h = height * (0.30 if class_name == "person" else 0.21)
    detections = [
        Detection(
            class_id=0,
            class_name=class_name,
            confidence=0.73 + 0.16 * abs(math.sin(t)),
            x1=max(0.0, cx - box_w / 2.0),
            y1=max(0.0, cy - box_h / 2.0),
            x2=min(float(width - 1), cx + box_w / 2.0),
            y2=min(float(height - 1), cy + box_h / 2.0),
            distance_m=None,
        )
    ]
    if camera_key == "front":
        detections.append(Detection(62, "tv", 0.88, width * 0.06, height * 0.10, width * 0.20, height * 0.26, None))
    elif camera_key == "left":
        detections.append(Detection(56, "chair", 0.82, width * 0.68, height * 0.18, width * 0.84, height * 0.44, None))
    else:
        detections.append(Detection(66, "keyboard", 0.80, width * 0.16, height * 0.14, width * 0.31, height * 0.27, None))
    if int(t) % 9 in (0, 1):
        detections.append(Detection(16, "dog", 0.66, width * 0.66, height * 0.50, width * 0.82, height * 0.74, None))
    return detections


def _filter_and_track(
    raw: dict[str, list[Detection]],
    cameras: dict[str, Any],
    trackers: dict[str, DetectionTracker],
    class_filter: ClassFilter,
    args: argparse.Namespace,
    now_s: float,
) -> tuple[dict[str, FilteredDetections], dict[str, list[TrackedDetection]], dict[str, list[TrackedDetection]]]:
    results: dict[str, FilteredDetections] = {}
    tracks: dict[str, list[TrackedDetection]] = {}
    stable: dict[str, list[TrackedDetection]] = {}
    for key in CAMERA_ORDER:
        result = class_filter.filter(raw.get(key, []), limit=MAX_DETECTIONS_PER_CAMERA)
        results[key] = result
        frame = cameras[key].last_frame
        shape = frame.shape[:2] if frame is not None else (int(args.height), int(args.width))
        active_tracks = trackers[key].update(result.accepted, now_s=now_s, frame_shape=shape)
        tracks[key] = active_tracks
        stable[key] = [track for track in active_tracks if track.stable] if args.temporal_filter else list(active_tracks)
    return results, tracks, stable


def render_console_v2(
    cameras: dict[str, Any],
    lidar_runtime: Any,
    point_history: deque[tuple[float, LidarPoint]],
    summary: LidarSectorSummary,
    lidar_state: LidarDistances,
    ttc_info: dict[str, TTCState],
    filter_results: dict[str, FilteredDetections],
    tracks: dict[str, list[TrackedDetection]],
    stable_tracks: dict[str, list[TrackedDetection]],
    risk: RiskStateV2,
    yolo: Any,
    recorder: DemoRecorder,
    args: argparse.Namespace,
    elapsed_s: float,
) -> np.ndarray:
    width = int(args.canvas_width)
    height = int(args.canvas_height)
    canvas = np.zeros((height, width, 3), dtype=np.uint8)
    canvas[:] = COLORS["bg"]
    color = STATUS_COLOR.get(risk.status, COLORS["unknown"])

    _draw_header(canvas, risk, yolo, lidar_runtime, args)
    _draw_camera_card(canvas, cameras["front"], filter_results["front"], tracks["front"], stable_tracks["front"], (20, 100, 980, 550), yolo, args, main=True)
    _draw_situation_panel(canvas, (1020, 100, 560, 550), point_history, summary, lidar_state, ttc_info, risk, args, lidar_runtime)
    _draw_camera_card(canvas, cameras["left"], filter_results["left"], tracks["left"], stable_tracks["left"], (20, 670, 480, 210), yolo, args, main=False)
    _draw_camera_card(canvas, cameras["right"], filter_results["right"], tracks["right"], stable_tracks["right"], (520, 670, 480, 210), yolo, args, main=False)
    _draw_system_panel(canvas, (1020, 670, 560, 210), cameras, lidar_runtime, filter_results, tracks, stable_tracks, ttc_info, yolo, recorder, args, elapsed_s)
    panel_border(canvas, (2, 2, width - 4, height - 4), color, 4 if risk.status in {"DANGER", "WARNING"} else 2)
    put_text(canvas, "q / Q / Esc exit", (width - 190, height - 14), scale=0.46, color=COLORS["muted"])
    if recorder.active:
        cv2.circle(canvas, (31, height - 24), 7, COLORS["red"], -1, cv2.LINE_AA)
        put_text(canvas, f"REC {recorder.frames}  {recorder.path}", (45, height - 18), scale=0.42, color=COLORS["text"])
    return canvas


def _draw_header(canvas: np.ndarray, risk: RiskStateV2, yolo: Any, lidar_runtime: Any, args: argparse.Namespace) -> None:
    w = canvas.shape[1]
    color = STATUS_COLOR.get(risk.status, COLORS["unknown"])
    cv2.rectangle(canvas, (0, 0), (w - 1, 80), COLORS["panel"], -1)
    cv2.line(canvas, (0, 79), (w - 1, 79), color, 3, cv2.LINE_AA)
    put_text(canvas, "VisionGuard", (24, 34), scale=1.0, color=COLORS["text"], thickness=2)
    put_text(canvas, "AI Helmet Situation Awareness", (26, 62), scale=0.52, color=COLORS["muted"])
    put_text(canvas, "THREE-CAM + LiDAR + YOLO", (500, 34), scale=0.72, color=(215, 230, 238), thickness=2)
    put_text(canvas, args.demo_subtitle, (500, 62), scale=0.45, color=COLORS["muted"])
    mode = f"OpenVINO {yolo.device} | YOLO {yolo.display_mode} | LiDAR {'REAL' if lidar_runtime.opened else 'WAITING'}"
    if args.class_profile == "all":
        mode = f"{mode} | DEBUG ALL CLASSES"
    put_text(canvas, mode, (1015, 24), scale=0.46, color=COLORS["muted"])
    cv2.rectangle(canvas, (1320, 12), (1572, 68), color, 2, cv2.LINE_AA)
    put_text(canvas, risk.status, (1340, 42), scale=0.86, color=color, thickness=2)
    put_text(canvas, f"SCORE {risk.risk_score:02d}  ACTION {risk.action}", (1340, 62), scale=0.38, color=COLORS["text"])


def _draw_camera_card(
    canvas: np.ndarray,
    cam: Any,
    filter_result: FilteredDetections,
    tracks: list[TrackedDetection],
    stable_tracks: list[TrackedDetection],
    rect: tuple[int, int, int, int],
    yolo: Any,
    args: argparse.Namespace,
    *,
    main: bool,
) -> None:
    x, y, w, h = rect
    fill_panel(canvas, rect)
    label = CAMERA_LABELS.get(cam.key, cam.name)
    put_text(canvas, label, (x + 14, y + 25), scale=0.60 if main else 0.52, color=COLORS["text"], thickness=2)
    put_text(canvas, f"CAM: {cam.device}", (x + 150 if not main else x + 180, y + 25), scale=0.42, color=COLORS["muted"])
    enabled = yolo.camera_states.get(cam.key, None).enabled if yolo.camera_states.get(cam.key, None) is not None else False
    yolo_text = f"YOLO: {yolo.display_mode} {yolo.device}" if enabled else "YOLO: DISABLED"
    put_text(canvas, yolo_text, (x + 14, y + 49), scale=0.44, color=COLORS["cyan"])
    put_text(canvas, f"DET {len(filter_result.accepted)}  STABLE {len(stable_tracks)}", (x + 260, y + 49), scale=0.42, color=COLORS["text"])
    blocked = filter_result.blocked_total
    if blocked:
        detail = f"Filtered irrelevant classes: {blocked}"
        if args.show_blocked:
            detail = f"{detail} ({_blocked_summary_one(filter_result)})"
        put_text(canvas, detail[:65], (x + 470 if main else x + 14, y + 49 if main else y + h - 12), scale=0.38, color=COLORS["gray"])

    image_rect = (x + 10, y + 60, w - 20, h - 70)
    meta = _draw_camera_image(canvas, cam, image_rect)
    if meta is not None:
        _draw_tracks(canvas, tracks, meta)
    panel_border(canvas, rect, COLORS["line"], 1)
    if main:
        put_text(canvas, "RIDING-SAFETY FILTER ACTIVE", (x + w - 310, y + 25), scale=0.43, color=COLORS["muted"])


def _draw_camera_image(canvas: np.ndarray, cam: Any, rect: tuple[int, int, int, int]) -> DrawMeta | None:
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w - 1, y + h - 1), (0, 0, 0), -1)
    if cam.last_frame is None:
        text = "CAMERA LOST"
        size, _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.9, 2)
        put_text(canvas, text, (x + (w - size[0]) // 2, y + h // 2), scale=0.9, color=COLORS["danger"], thickness=2)
        return None
    frame = cam.last_frame
    src_h, src_w = frame.shape[:2]
    scale = min(w / max(1, src_w), h / max(1, src_h))
    draw_w = max(1, int(round(src_w * scale)))
    draw_h = max(1, int(round(src_h * scale)))
    resized = cv2.resize(frame, (draw_w, draw_h), interpolation=cv2.INTER_AREA)
    draw_x = x + (w - draw_w) // 2
    draw_y = y + (h - draw_h) // 2
    canvas[draw_y:draw_y + draw_h, draw_x:draw_x + draw_w] = resized
    return DrawMeta(src_w, src_h, scale, draw_x, draw_y, draw_w, draw_h)


def _draw_tracks(canvas: np.ndarray, tracks: list[TrackedDetection], meta: DrawMeta) -> None:
    for track in tracks[:MAX_DETECTIONS_PER_CAMERA]:
        x1 = int(round(meta.draw_x + track.x1 * meta.scale))
        y1 = int(round(meta.draw_y + track.y1 * meta.scale))
        x2 = int(round(meta.draw_x + track.x2 * meta.scale))
        y2 = int(round(meta.draw_y + track.y2 * meta.scale))
        x1 = int(np.clip(x1, meta.draw_x, meta.draw_x + meta.draw_w - 1))
        x2 = int(np.clip(x2, meta.draw_x, meta.draw_x + meta.draw_w - 1))
        y1 = int(np.clip(y1, meta.draw_y, meta.draw_y + meta.draw_h - 1))
        y2 = int(np.clip(y2, meta.draw_y, meta.draw_y + meta.draw_h - 1))
        if x2 <= x1 or y2 <= y1:
            continue
        base_color = CLASS_COLOR.get(track.class_name.lower(), COLORS["gray"])
        color = base_color if track.stable else _dim(base_color)
        thickness = 2 if track.stable else 1
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, thickness, cv2.LINE_AA)
        label = track.label if track.stable else f"{track.class_name} pending"
        size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.43, 1)
        cv2.rectangle(canvas, (x1, max(0, y1 - size[1] - 8)), (x1 + size[0] + 8, y1), (0, 0, 0), -1)
        put_text(canvas, label, (x1 + 4, y1 - 4), scale=0.43, color=color)


def _draw_situation_panel(
    canvas: np.ndarray,
    rect: tuple[int, int, int, int],
    point_history: deque[tuple[float, LidarPoint]],
    summary: LidarSectorSummary,
    lidar_state: LidarDistances,
    ttc_info: dict[str, TTCState],
    risk: RiskStateV2,
    args: argparse.Namespace,
    lidar_runtime: Any,
) -> None:
    x, y, w, h = rect
    fill_panel(canvas, rect)
    radar = _render_radar([point for _, point in point_history], summary, lidar_state, risk.status, args, lidar_runtime, size=320)
    canvas[y + 20:y + 340, x + 20:x + 340] = radar
    _draw_risk_card(canvas, (x + 355, y + 20, w - 375, 320), risk)
    _draw_distance_card(canvas, (x + 20, y + 360, w - 40, h - 380), lidar_state, ttc_info, args)
    panel_border(canvas, rect, COLORS["line"], 1)


def _render_radar(
    points: Iterable[LidarPoint],
    summary: LidarSectorSummary,
    lidar_state: LidarDistances,
    status: str,
    args: argparse.Namespace,
    lidar_runtime: Any,
    *,
    size: int,
) -> np.ndarray:
    radar = np.zeros((size, size, 3), dtype=np.uint8)
    radar[:] = (4, 7, 10)
    center = size // 2
    px_per_m = (size * 0.42) / MAX_RADAR_M
    for meters in (1, 2, 3):
        radius = int(round(meters * px_per_m))
        cv2.circle(radar, (center, center), radius, (72, 82, 90), 1, cv2.LINE_AA)
        put_text(radar, f"{meters}m", (center + radius + 3, center - 4), scale=0.34, color=COLORS["muted"])
    for angle, label, offset in ((0, "FRONT", (-30, 14)), (90, "LEFT", (10, 5)), (180, "BACK", (-25, -8)), (270, "RIGHT", (-58, 5))):
        end = _project_radar(angle, MAX_RADAR_M, center, px_per_m)
        cv2.line(radar, (center, center), end, (82, 95, 104), 1, cv2.LINE_AA)
        lx, ly = _project_radar(angle, MAX_RADAR_M * 1.05, center, px_per_m)
        put_text(radar, label, (lx + offset[0], ly + offset[1]), scale=0.38, color=COLORS["muted"])
    for point in points:
        if not point.valid or point.distance_m <= 0 or point.distance_m > MAX_RADAR_M:
            continue
        mm = point.distance_m * 1000.0
        color = _distance_color(mm, args.warn_mm, args.danger_mm, args.critical_mm)
        cv2.circle(radar, _project_radar(point.angle_deg, point.distance_m, center, px_per_m), 2, color, -1, cv2.LINE_AA)
    if summary.nearest_angle_deg is not None and summary.nearest_distance_m is not None:
        p = _project_radar(summary.nearest_angle_deg, min(summary.nearest_distance_m, MAX_RADAR_M), center, px_per_m)
        cv2.circle(radar, p, 6, STATUS_COLOR.get(status, COLORS["unknown"]), 2, cv2.LINE_AA)
    cv2.circle(radar, (center, center), 6, COLORS["text"], -1, cv2.LINE_AA)
    cv2.arrowedLine(radar, (center, center), _project_radar(0, 0.34, center, px_per_m), COLORS["text"], 2, cv2.LINE_AA, tipLength=0.35)
    put_text(radar, "LiDAR 360 PROXIMITY", (12, 25), scale=0.52, color=COLORS["text"], thickness=2)
    if lidar_state.nearest_mm is None:
        put_text(radar, "LiDAR WAITING", (75, center), scale=0.50, color=COLORS["unknown"], thickness=2)
    else:
        put_text(radar, f"NEAREST {int(round(lidar_state.nearest_mm))} mm", (82, size - 38), scale=0.44, color=STATUS_COLOR.get(status, COLORS["unknown"]), thickness=2)
        put_text(radar, f"ACTIVE {lidar_state.active_sector}", (92, size - 17), scale=0.39, color=COLORS["text"])
    put_text(radar, f"pkt {lidar_runtime.lidar.packets_received}", (12, size - 18), scale=0.36, color=COLORS["muted"])
    panel_border(radar, (0, 0, size, size), STATUS_COLOR.get(status, COLORS["unknown"]), 2)
    return radar


def _project_radar(angle_deg: float, distance_m: float, center: int, px_per_m: float) -> tuple[int, int]:
    angle = np.deg2rad(float(angle_deg) % 360.0)
    distance = min(MAX_RADAR_M, max(0.0, float(distance_m)))
    return center - int(round(np.sin(angle) * distance * px_per_m)), center - int(round(np.cos(angle) * distance * px_per_m))


def _draw_risk_card(canvas: np.ndarray, rect: tuple[int, int, int, int], risk: RiskStateV2) -> None:
    x, y, w, h = rect
    fill_panel(canvas, rect, COLORS["panel2"])
    color = STATUS_COLOR.get(risk.status, COLORS["unknown"])
    put_text(canvas, "RISK ANALYSIS", (x + 12, y + 28), scale=0.52, color=COLORS["text"], thickness=2)
    put_text(canvas, f"STATUS: {risk.status}", (x + 12, y + 62), scale=0.58, color=color, thickness=2)
    lines = [
        f"SCORE: {risk.risk_score} / 100",
        f"REASON: {risk.reason}",
        f"SECTOR: {risk.active_sector}",
        f"OBJECT: {risk.object_summary}",
        f"TTC: {risk.ttc_summary}",
        f"ACTION: {risk.action}",
    ]
    yy = y + 94
    for line in lines:
        for chunk in wrap_text(line, 28):
            put_text(canvas, chunk, (x + 12, yy), scale=0.405, color=COLORS["text"])
            yy += 22
    panel_border(canvas, rect, color, 1)


def _draw_distance_card(canvas: np.ndarray, rect: tuple[int, int, int, int], lidar_state: LidarDistances, ttc_info: dict[str, TTCState], args: argparse.Namespace) -> None:
    x, y, w, h = rect
    fill_panel(canvas, rect, COLORS["panel2"])
    put_text(canvas, "DIRECTION DISTANCE + TTC", (x + 14, y + 28), scale=0.52, color=COLORS["text"], thickness=2)
    values = [("FRONT", lidar_state.front_mm), ("LEFT", lidar_state.left_mm), ("RIGHT", lidar_state.right_mm), ("BACK", lidar_state.back_mm)]
    col_w = w // 4
    for idx, (label, mm) in enumerate(values):
        color = _distance_color(mm, args.warn_mm, args.danger_mm, args.critical_mm)
        ttc = ttc_info.get(label)
        ttc_text = "TTC n/a" if ttc is None or ttc.ttc_sec is None else f"TTC {ttc.ttc_sec:.1f}s"
        speed_text = "" if ttc is None or ttc.speed_mm_s <= 50 else f"+{ttc.speed_mm_s:.0f}mm/s"
        xx = x + idx * col_w + 14
        put_text(canvas, label, (xx, y + 67), scale=0.47, color=COLORS["muted"])
        put_text(canvas, "n/a" if mm is None else f"{int(round(mm))}", (xx, y + 106), scale=0.74, color=color, thickness=2)
        put_text(canvas, "mm", (xx, y + 132), scale=0.39, color=COLORS["muted"])
        put_text(canvas, ttc_text, (xx, y + 157), scale=0.36, color=COLORS["text"])
        if speed_text:
            put_text(canvas, speed_text, (xx, y + 178), scale=0.34, color=COLORS["warning"])
    panel_border(canvas, rect, COLORS["line"], 1)


def _draw_system_panel(
    canvas: np.ndarray,
    rect: tuple[int, int, int, int],
    cameras: dict[str, Any],
    lidar_runtime: Any,
    filter_results: dict[str, FilteredDetections],
    tracks: dict[str, list[TrackedDetection]],
    stable_tracks: dict[str, list[TrackedDetection]],
    ttc_info: dict[str, TTCState],
    yolo: Any,
    recorder: DemoRecorder,
    args: argparse.Namespace,
    elapsed_s: float,
) -> None:
    x, y, w, h = rect
    fill_panel(canvas, rect)
    put_text(canvas, "SYSTEM TELEMETRY", (x + 14, y + 28), scale=0.55, color=COLORS["text"], thickness=2)
    blocked = _blocked_summary(filter_results)
    ttc_best = _best_ttc_text(ttc_info)
    lines = [
        f"CAMERA FPS  front={cameras['front'].fps:.1f} left={cameras['left'].fps:.1f} right={cameras['right'].fps:.1f}",
        f"YOLO FPS {yolo.fps:.1f}  cameras={','.join(yolo.enabled_cameras) or 'none'}  sched={getattr(yolo, 'last_scheduled_camera', 'none')}",
        f"DETECTIONS  front={len(filter_results['front'].accepted)} left={len(filter_results['left'].accepted)} right={len(filter_results['right'].accepted)}",
        f"TRACKS stable/all  {sum(len(v) for v in stable_tracks.values())}/{sum(len(v) for v in tracks.values())}",
        f"LiDAR packets={lidar_runtime.packets_window}/s total={lidar_runtime.lidar.packets_received}",
        f"LiDAR points={lidar_runtime.points_window}/s total={lidar_runtime.lidar.points_received} bytes={lidar_runtime.lidar.bytes_received}",
        f"FILTERED CLASSES {blocked}",
        f"TTC {ttc_best}",
        f"USB {args.front}  {args.left}  {args.right}  {args.lidar_port}",
        f"{args.demo_watermark}  elapsed={elapsed_s:.1f}s  record={'ON' if recorder.active else 'OFF'}",
    ]
    yy = y + 55
    for line in lines:
        put_text(canvas, line[:88], (x + 14, yy), scale=0.39, color=COLORS["text"])
        yy += 19
    panel_border(canvas, rect, COLORS["line"], 1)


def _summary_to_mm(summary: LidarSectorSummary) -> dict[str, float | None]:
    return {
        "nearest": _mm_float(summary.nearest_distance_m),
        "FRONT": _mm_float(summary.front_min_m),
        "LEFT": _mm_float(summary.left_min_m),
        "RIGHT": _mm_float(summary.right_min_m),
        "BACK": _mm_float(summary.rear_min_m),
    }


def _log_status(
    cameras: dict[str, Any],
    lidar_runtime: Any,
    lidar_state: LidarDistances,
    ttc_info: dict[str, TTCState],
    filter_results: dict[str, FilteredDetections],
    tracks: dict[str, list[TrackedDetection]],
    stable_tracks: dict[str, list[TrackedDetection]],
    risk: RiskStateV2,
    yolo: Any,
) -> None:
    LOGGER.info(
        "timestamp=%.3f status=%s risk_score=%d reason=%s action=%s front_fps=%.1f left_fps=%.1f right_fps=%.1f yolo_mode=%s yolo_device=%s yolo_cameras=%s yolo_fps=%.1f yolo_sched_camera=%s front_det=%d left_det=%d right_det=%d stable_tracks=%d blocked_count=%d filtered_classes=%s nearest_mm=%s front_mm=%s left_mm=%s right_mm=%s back_mm=%s ttc=%s lidar_packets=%d lidar_points=%d",
        time.time(),
        risk.status,
        risk.risk_score,
        risk.reason,
        risk.action,
        cameras["front"].fps,
        cameras["left"].fps,
        cameras["right"].fps,
        yolo.display_mode,
        yolo.device,
        ",".join(yolo.enabled_cameras) or "none",
        yolo.fps,
        getattr(yolo, "last_scheduled_camera", "none"),
        len(filter_results["front"].accepted),
        len(filter_results["left"].accepted),
        len(filter_results["right"].accepted),
        sum(len(values) for values in stable_tracks.values()),
        sum(result.blocked_total for result in filter_results.values()),
        _blocked_summary(filter_results),
        _mm_text(lidar_state.nearest_mm),
        _mm_text(lidar_state.front_mm),
        _mm_text(lidar_state.left_mm),
        _mm_text(lidar_state.right_mm),
        _mm_text(lidar_state.back_mm),
        _best_ttc_text(ttc_info),
        lidar_runtime.packets_window,
        lidar_runtime.points_window,
    )


def _save_screenshot(canvas: np.ndarray, path_arg: str) -> None:
    path = Path(path_arg)
    if not path.is_absolute():
        path = ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    ok = cv2.imwrite(str(path), canvas)
    if ok:
        LOGGER.info("Saved screenshot: %s", path)
    else:
        LOGGER.warning("Failed to save screenshot: %s", path)


def _blocked_summary(results: dict[str, FilteredDetections]) -> str:
    counts: dict[str, int] = {}
    for result in results.values():
        for name, count in result.blocked_counts.items():
            counts[name] = counts.get(name, 0) + count
    if not counts:
        return "none"
    return ",".join(f"{name}:{counts[name]}" for name in sorted(counts)[:8])


def _blocked_summary_one(result: FilteredDetections) -> str:
    if not result.blocked_counts:
        return "none"
    return ",".join(f"{name}:{count}" for name, count in sorted(result.blocked_counts.items())[:5])


def _best_ttc_text(ttc_info: dict[str, TTCState]) -> str:
    valid = [state for state in ttc_info.values() if state.ttc_sec is not None]
    if not valid:
        return "none"
    state = min(valid, key=lambda item: item.ttc_sec if item.ttc_sec is not None else 999.0)
    return f"{state.sector} {state.ttc_sec:.1f}s +{state.speed_mm_s:.0f}mm/s"


def _distance_color(mm: float | None, warn_mm: float, danger_mm: float, critical_mm: float) -> tuple[int, int, int]:
    if mm is None:
        return COLORS["unknown"]
    if mm <= critical_mm:
        return COLORS["danger"]
    if mm <= danger_mm:
        return COLORS["danger"]
    if mm <= warn_mm:
        return COLORS["warning"]
    return COLORS["safe"]


def _dim(color: tuple[int, int, int]) -> tuple[int, int, int]:
    return tuple(int(max(25, channel * 0.48)) for channel in color)


def _mm_float(value_m: float | None) -> float | None:
    return None if value_m is None else float(value_m) * 1000.0


def _mm_text(value_mm: float | None) -> str:
    return "n/a" if value_mm is None else str(int(round(value_mm)))


if __name__ == "__main__":
    raise SystemExit(main())

