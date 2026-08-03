#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import logging
import math
import os
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cv2
import numpy as np

from visionguard.config import load_config, setup_logging
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.lidar.types import LidarPoint, LidarScan, LidarSectorSummary
from visionguard.types import Detection
from visionguard.yolo.openvino_yolo import LetterboxMeta, OpenVINOYOLO

LOGGER = logging.getLogger("visionguard_operator_console")

FOURCC = "MJPG"
DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
DEFAULT_FPS = 30
WINDOW_NAME = "VisionGuard Operator Console"
MAX_RADAR_M = 3.0
POINT_HISTORY_S = 0.55
MAX_DETECTIONS_PER_CAMERA = 20
HIGH_RISK_CLASSES = {"person", "bicycle", "car", "motorcycle", "bus", "truck"}
CAMERA_ORDER = ("front", "left", "right")
CAMERA_LABELS = {"front": "FRONT_MAIN", "left": "REAR_LEFT", "right": "REAR_RIGHT"}
CAMERA_SECTORS = {"front": "FRONT", "left": "LEFT", "right": "RIGHT"}

COLORS = {
    "bg": (10, 12, 16),
    "panel": (22, 26, 32),
    "panel2": (15, 18, 23),
    "line": (70, 82, 94),
    "text": (238, 243, 247),
    "muted": (154, 168, 180),
    "safe": (40, 220, 90),
    "warning": (0, 220, 255),
    "danger": (40, 40, 235),
    "unknown": (150, 160, 170),
    "cyan": (80, 230, 230),
}

STATUS_COLOR = {
    "SAFE": COLORS["safe"],
    "WARNING": COLORS["warning"],
    "DANGER": COLORS["danger"],
    "UNKNOWN": COLORS["unknown"],
}


@dataclass
class CameraRuntime:
    key: str
    name: str
    device: str
    cap: cv2.VideoCapture | None = None
    frames_total: int = 0
    frames_window: int = 0
    read_failures: int = 0
    open_failures: int = 0
    last_frame: np.ndarray | None = None
    last_open_attempt_s: float = 0.0
    last_warning_s: float = 0.0
    fps: float = 0.0


@dataclass
class LidarRuntime:
    lidar: TMiniPlusLidar
    opened: bool = False
    last_open_attempt_s: float = 0.0
    last_warning_s: float = 0.0
    packets_window: int = 0
    points_window: int = 0


@dataclass
class YoloCameraState:
    key: str
    enabled: bool = False
    detections: list[Detection] = field(default_factory=list)
    updated_s: float = 0.0
    last_submitted_frame: int = -1
    last_inference_ms: float | None = None


@dataclass
class YoloJob:
    camera_key: str
    frame: np.ndarray
    submitted_s: float


@dataclass
class YoloRuntime:
    requested_mode: str
    active_mode: str = "off"
    display_mode: str = "OFF"
    device: str = "CPU"
    model_path: Path | None = None
    labels_source: str = ""
    engine: OpenVINOYOLO | None = None
    camera_states: dict[str, YoloCameraState] = field(default_factory=dict)
    enabled_cameras: list[str] = field(default_factory=list)
    lock: Any = field(default_factory=threading.Lock)
    stop_event: Any = field(default_factory=threading.Event)
    worker_thread: threading.Thread | None = None
    pending_job: YoloJob | None = None
    busy: bool = False
    rr_index: int = 0
    inferences_total: int = 0
    inferences_window: int = 0
    fps: float = 0.0
    model_fps: float = 0.0
    last_submit_s: float = 0.0
    last_warning_s: float = 0.0
    load_error: str = ""


@dataclass(frozen=True)
class DrawMeta:
    src_w: int
    src_h: int
    scale: float
    draw_x: int
    draw_y: int
    draw_w: int
    draw_h: int


@dataclass
class RiskState:
    status: str
    primary_reason: str
    secondary_reason: str
    active_sector: str
    object_detected: bool
    object_summary: str
    risk_score: int
    action: str


class RiskStabilizer:
    def __init__(self) -> None:
        self.current: RiskState | None = None
        self.changed_s = 0.0
        self.smoothed_score: float | None = None

    def update(self, raw: RiskState, now_s: float) -> RiskState:
        if self.smoothed_score is None:
            self.smoothed_score = float(raw.risk_score)
        else:
            self.smoothed_score = 0.7 * self.smoothed_score + 0.3 * float(raw.risk_score)
        raw.risk_score = int(round(self.smoothed_score))

        if self.current is None:
            self.current = raw
            self.changed_s = now_s
            return raw

        previous = self.current
        if previous.status == "DANGER" and raw.status != "DANGER" and now_s - self.changed_s < 0.8:
            previous.risk_score = max(previous.risk_score, raw.risk_score)
            return previous
        if previous.status == "WARNING" and raw.status in {"SAFE", "UNKNOWN"} and now_s - self.changed_s < 0.5:
            previous.risk_score = max(previous.risk_score, raw.risk_score)
            return previous
        if raw.status != previous.status:
            self.changed_s = now_s
        self.current = raw
        return raw


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()
    _setup_logging()

    show_window = not args.headless
    if show_window and not _has_display():
        LOGGER.warning("No DISPLAY/WAYLAND_DISPLAY detected. Falling back to headless mode to avoid OpenCV window crashes.")
        show_window = False

    enabled_cameras = _parse_yolo_cameras(args.yolo_cameras)
    yolo = _initialize_yolo(args, enabled_cameras)
    if args.yolo_mode == "real" and yolo.active_mode != "real":
        LOGGER.error("YOLO real mode failed: %s", yolo.load_error or "model unavailable")
        return 1

    cameras = {
        "front": CameraRuntime("front", "FRONT_MAIN", args.front),
        "left": CameraRuntime("left", "REAR_LEFT", args.left),
        "right": CameraRuntime("right", "REAR_RIGHT", args.right),
    }
    lidar_runtime = LidarRuntime(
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
    point_history: deque[tuple[float, LidarPoint]] = deque(maxlen=20000)
    risk_stabilizer = RiskStabilizer()
    _start_yolo_worker(yolo)

    LOGGER.info(
        "VisionGuard Operator Console start: front=%s left=%s right=%s lidar=%s baud=%d camera=%dx%d@%d %s canvas=%dx%d scale=%.2f headless=%s yolo=%s device=%s yolo_cameras=%s model=%s",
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
        yolo.model_path or "none",
    )

    start_s = time.monotonic()
    last_report_s = start_s
    last_packets_total = 0
    last_points_total = 0
    summary = _empty_summary(args.angle_offset_deg)
    risk = RiskState("UNKNOWN", "LiDAR waiting", "", "UNKNOWN", False, "none", 30, "SENSOR WAITING")

    try:
        now_s = time.monotonic()
        for cam in cameras.values():
            _try_open_camera(cam, args.width, args.height, args.fps, now_s)
        _try_open_lidar(lidar_runtime, now_s)

        while True:
            now_s = time.monotonic()
            if args.seconds > 0 and now_s - start_s >= args.seconds:
                break

            for cam in cameras.values():
                _read_camera(cam, args.width, args.height, args.fps, now_s)

            _schedule_yolo(yolo, cameras, args, now_s)
            _read_lidar(lidar_runtime, point_history, args.min_distance_mm, now_s)
            _prune_points(point_history, now_s)
            summary = _summarize_points(lidar_runtime.lidar, point_history, args.angle_offset_deg)
            detections = _visible_detections_by_camera(yolo, now_s, args.detection_ttl_sec)
            raw_risk = compute_risk_state(summary, detections, args.warn_mm, args.danger_mm)
            risk = risk_stabilizer.update(raw_risk, now_s)

            if show_window:
                canvas = render_console(cameras, lidar_runtime, point_history, summary, detections, risk, yolo, args)
                cv2.imshow(WINDOW_NAME, _scale_for_display(canvas, args.display_scale))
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
                _log_status(cameras, lidar_runtime, summary, detections, risk, yolo)
                last_report_s = now_s

    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    finally:
        elapsed_s = max(1e-6, time.monotonic() - start_s)
        _stop_yolo_worker(yolo)
        for cam in cameras.values():
            _release_camera(cam)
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
        "VisionGuard Operator Console stopped: elapsed=%.1fs status=%s risk_score=%d reason=%s action=%s avg_front_fps=%.1f avg_left_fps=%.1f avg_right_fps=%.1f yolo_fps=%.1f lidar_packets=%d lidar_points=%d bytes=%d",
        elapsed_s,
        risk.status,
        risk.risk_score,
        risk.primary_reason,
        risk.action,
        cameras["front"].frames_total / elapsed_s,
        cameras["left"].frames_total / elapsed_s,
        cameras["right"].frames_total / elapsed_s,
        yolo.fps,
        lidar_runtime.lidar.packets_received,
        lidar_runtime.lidar.points_received,
        lidar_runtime.lidar.bytes_received,
    )
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VisionGuard Operator Console: three-camera + LiDAR + YOLO situation awareness UI.")
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default="/dev/ttyUSB0")
    parser.add_argument("--lidar-baud", "--baud", dest="lidar_baud", type=int, default=230400)
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS)
    parser.add_argument("--display-scale", type=float, default=0.75)
    parser.add_argument("--canvas-width", type=int, default=1600)
    parser.add_argument("--canvas-height", type=int, default=900)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--seconds", type=float, default=0.0)
    parser.add_argument("--min-distance-mm", type=float, default=250.0)
    parser.add_argument("--warn-mm", type=float, default=1000.0)
    parser.add_argument("--danger-mm", type=float, default=500.0)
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
    return parser


def _setup_logging() -> None:
    try:
        setup_logging(load_config())
    except Exception:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", force=True)


def _has_display() -> bool:
    if sys.platform.startswith("linux"):
        return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    return True


def _parse_yolo_cameras(value: str) -> list[str]:
    raw = [item.strip().lower() for item in str(value or "front").split(",") if item.strip()]
    if not raw or "all" in raw:
        return ["front", "left", "right"]
    selected: list[str] = []
    for item in raw:
        if item not in CAMERA_ORDER:
            raise ValueError(f"Unsupported --yolo-cameras value: {item}")
        if item not in selected:
            selected.append(item)
    return selected


def _try_open_camera(cam: CameraRuntime, width: int, height: int, fps: int, now_s: float) -> None:
    if cam.cap is not None and cam.cap.isOpened():
        return
    if now_s - cam.last_open_attempt_s < 2.0:
        return
    cam.last_open_attempt_s = now_s
    cap = cv2.VideoCapture(cam.device, cv2.CAP_V4L2)
    if not cap.isOpened():
        cam.open_failures += 1
        cam.cap = None
        cam.last_frame = None
        _warn_camera(cam, now_s, "Unable to open %s camera at %s", cam.name, cam.device)
        return
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*FOURCC))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, int(width))
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, int(height))
    cap.set(cv2.CAP_PROP_FPS, int(fps))
    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    actual_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    cam.cap = cap
    cam.read_failures = 0
    LOGGER.info("Opened %s %s requested=%dx%d@%d %s actual=%dx%d@%.1f", cam.name, cam.device, width, height, fps, FOURCC, actual_w, actual_h, actual_fps)


def _read_camera(cam: CameraRuntime, width: int, height: int, fps: int, now_s: float) -> None:
    if cam.cap is None or not cam.cap.isOpened():
        _try_open_camera(cam, width, height, fps, now_s)
        return
    ok, frame = cam.cap.read()
    if ok and frame is not None and frame.size > 0:
        cam.last_frame = frame
        cam.frames_total += 1
        cam.frames_window += 1
        cam.read_failures = 0
        return
    cam.last_frame = None
    cam.read_failures += 1
    _warn_camera(cam, now_s, "%s camera read failed at %s", cam.name, cam.device)
    if cam.read_failures >= 30:
        _release_camera(cam)
        cam.read_failures = 0


def _release_camera(cam: CameraRuntime) -> None:
    if cam.cap is None:
        return
    try:
        cam.cap.release()
    except Exception as exc:
        LOGGER.debug("Ignoring camera release error for %s: %s", cam.name, exc)
    cam.cap = None


def _warn_camera(cam: CameraRuntime, now_s: float, message: str, *args: object) -> None:
    if now_s - cam.last_warning_s >= 1.0:
        LOGGER.warning(message, *args)
        cam.last_warning_s = now_s


def _try_open_lidar(runtime: LidarRuntime, now_s: float) -> None:
    if runtime.opened and runtime.lidar.is_open():
        return
    if now_s - runtime.last_open_attempt_s < 2.0:
        return
    runtime.last_open_attempt_s = now_s
    try:
        runtime.lidar.open()
        runtime.opened = True
        LOGGER.info("T-mini Plus LiDAR opened: %s @ %d", runtime.lidar.port, runtime.lidar.baud)
    except Exception as exc:
        runtime.opened = False
        if now_s - runtime.last_warning_s >= 2.0:
            LOGGER.warning("T-mini Plus LiDAR open failed: %s", exc)
            runtime.last_warning_s = now_s


def _read_lidar(runtime: LidarRuntime, history: deque[tuple[float, LidarPoint]], min_distance_mm: float, now_s: float) -> None:
    if not runtime.opened or not runtime.lidar.is_open():
        runtime.opened = False
        _try_open_lidar(runtime, now_s)
        return
    try:
        scan = runtime.lidar.read_scan()
    except Exception as exc:
        runtime.opened = False
        if now_s - runtime.last_warning_s >= 1.0:
            LOGGER.warning("T-mini Plus LiDAR read failed: %s", exc)
            runtime.last_warning_s = now_s
        try:
            runtime.lidar.close()
        except Exception as close_exc:
            LOGGER.debug("Ignoring LiDAR close after read failure: %s", close_exc)
        return
    min_m = max(0.0, float(min_distance_mm) / 1000.0)
    for point in scan.points:
        if point.valid and point.distance_m >= min_m:
            history.append((now_s, point))


def _prune_points(history: deque[tuple[float, LidarPoint]], now_s: float) -> None:
    while history and now_s - history[0][0] > POINT_HISTORY_S:
        history.popleft()


def _summarize_points(lidar: TMiniPlusLidar, history: deque[tuple[float, LidarPoint]], angle_offset_deg: float) -> LidarSectorSummary:
    if not history:
        return _empty_summary(angle_offset_deg)
    scan = LidarScan(time.time(), [point for _, point in history], source="operator_console", mode="real", angle_offset_deg=angle_offset_deg)
    return lidar.summarize_scan(scan)


def _empty_summary(angle_offset_deg: float) -> LidarSectorSummary:
    return LidarSectorSummary(source="operator_console", mode="real", angle_offset_deg=angle_offset_deg)


def _initialize_yolo(args: argparse.Namespace, enabled_cameras: list[str]) -> YoloRuntime:
    requested = str(args.yolo_mode).lower()
    runtime = YoloRuntime(requested_mode=requested, active_mode="off", display_mode="OFF", device=str(args.yolo_device), enabled_cameras=list(enabled_cameras))
    runtime.camera_states = {key: YoloCameraState(key, enabled=key in enabled_cameras) for key in CAMERA_ORDER}
    if requested == "off":
        return runtime
    if requested == "mock":
        runtime.active_mode = "mock"
        runtime.display_mode = "MOCK"
        return runtime

    model_path = _resolve_yolo_model(args.yolo_model)
    runtime.model_path = model_path
    if model_path is None:
        runtime.load_error = "No YOLO model found"
        if requested == "auto":
            runtime.display_mode = "AUTO->OFF"
            LOGGER.warning("YOLO auto mode disabled: %s", runtime.load_error)
            return runtime
        return runtime

    labels, labels_source = _load_labels(model_path)
    runtime.labels_source = labels_source
    devices_to_try = [str(args.yolo_device)]
    if requested == "auto" and str(args.yolo_device) != "CPU":
        devices_to_try.append("CPU")
    errors: list[str] = []
    for device in devices_to_try:
        try:
            engine = OpenVINOYOLO(_yolo_config(args, model_path, device), mock=False)
            if labels:
                engine.classes = labels
            engine.load()
            _patch_yolo_input_layout(engine)
            runtime.engine = engine
            runtime.active_mode = "real"
            runtime.display_mode = "AUTO->REAL" if requested == "auto" else "REAL"
            runtime.device = device
            LOGGER.info("YOLO labels: %s", labels_source or "built-in/default")
            return runtime
        except Exception as exc:
            errors.append(f"{device}: {exc}")
    runtime.load_error = " | ".join(errors)
    if requested == "auto":
        runtime.active_mode = "off"
        runtime.display_mode = "AUTO->OFF"
        LOGGER.warning("YOLO auto mode fell back to OFF: %s", runtime.load_error)
    return runtime


def _yolo_config(args: argparse.Namespace, model_path: Path, device: str) -> dict[str, Any]:
    return {
        "mode": "real",
        "model": str(model_path),
        "device": device,
        "conf": float(args.yolo_conf),
        "iou_threshold": float(args.yolo_iou),
        "input_size": int(args.yolo_imgsz),
        "camera": "front_main",
        "allowed_classes": [],
    }


def _resolve_yolo_model(model_arg: str) -> Path | None:
    if model_arg:
        path = Path(model_arg)
        if not path.is_absolute():
            path = ROOT / path
        return path if path.exists() else None
    exact = ROOT / "models" / "yolov8n_openvino_model" / "yolov8n.xml"
    candidates = [exact]
    candidates.extend(sorted((ROOT / "models").glob("**/*.xml")))
    candidates.extend(sorted((ROOT / "models").glob("**/*.onnx")))
    seen: set[Path] = set()
    for path in candidates:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        if path.exists() and path.suffix.lower() in {".xml", ".onnx"}:
            LOGGER.info("YOLO model found: %s", path)
            return path
    return None


def _load_labels(model_path: Path) -> tuple[list[str], str]:
    metadata = model_path.parent / "metadata.yaml"
    if metadata.exists():
        try:
            import yaml

            data = yaml.safe_load(metadata.read_text(encoding="utf-8")) or {}
            names = data.get("names")
            if isinstance(names, dict):
                return [str(names[key]) for key in sorted(names, key=lambda item: int(item))], str(metadata)
            if isinstance(names, list):
                return [str(item) for item in names], str(metadata)
        except Exception as exc:
            LOGGER.warning("Unable to read YOLO metadata labels from %s: %s", metadata, exc)
    for directory in (model_path.parent, ROOT / "models"):
        for name in ("labels.txt", "classes.txt", "coco.names"):
            path = directory / name
            if path.exists():
                labels = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
                if labels:
                    return labels, str(path)
    return [str(idx) for idx in range(80)], "class_id fallback"


def _patch_yolo_input_layout(engine: OpenVINOYOLO) -> None:
    shape_obj = getattr(getattr(engine, "input_layer", None), "shape", None)
    try:
        shape = [int(dim) for dim in list(shape_obj)]
    except Exception:
        LOGGER.info("YOLO input layout: default NCHW-compatible")
        return
    if len(shape) != 4:
        LOGGER.info("YOLO input layout: default for shape %s", shape)
        return
    if shape[1] == 3:
        LOGGER.info("YOLO input layout: NCHW")
        return
    if shape[-1] != 3:
        LOGGER.info("YOLO input layout: default for shape %s", shape)
        return

    input_h = shape[1] if shape[1] > 0 else engine.input_height
    input_w = shape[2] if shape[2] > 0 else engine.input_width
    engine.input_width = int(input_w)
    engine.input_height = int(input_h)

    def _preprocess_nhwc(frame: np.ndarray) -> tuple[np.ndarray, LetterboxMeta]:
        orig_height, orig_width = frame.shape[:2]
        ratio = min(engine.input_width / max(1, orig_width), engine.input_height / max(1, orig_height))
        new_width = max(1, int(round(orig_width * ratio)))
        new_height = max(1, int(round(orig_height * ratio)))
        resized = cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
        canvas = np.full((engine.input_height, engine.input_width, 3), 114, dtype=np.uint8)
        pad_x = (engine.input_width - new_width) // 2
        pad_y = (engine.input_height - new_height) // 2
        canvas[pad_y:pad_y + new_height, pad_x:pad_x + new_width] = resized
        rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
        tensor = rgb[None].astype(np.float32) / 255.0
        return tensor, LetterboxMeta(orig_width, orig_height, engine.input_width, engine.input_height, ratio, pad_x, pad_y)

    engine._preprocess = _preprocess_nhwc  # type: ignore[method-assign]
    LOGGER.info("YOLO input layout: NHWC")


def _start_yolo_worker(runtime: YoloRuntime) -> None:
    if runtime.active_mode != "real" or runtime.engine is None or runtime.worker_thread is not None:
        return
    runtime.worker_thread = threading.Thread(target=_yolo_worker_loop, args=(runtime,), name="visionguard-operator-yolo", daemon=True)
    runtime.worker_thread.start()


def _stop_yolo_worker(runtime: YoloRuntime) -> None:
    runtime.stop_event.set()
    if runtime.worker_thread is not None:
        runtime.worker_thread.join(timeout=2.0)
        runtime.worker_thread = None


def _yolo_worker_loop(runtime: YoloRuntime) -> None:
    while not runtime.stop_event.is_set():
        with runtime.lock:
            job = runtime.pending_job
            runtime.pending_job = None
            runtime.busy = job is not None
        if job is None:
            runtime.stop_event.wait(0.003)
            continue
        _run_real_yolo(runtime, job)
        with runtime.lock:
            runtime.busy = False


def _schedule_yolo(runtime: YoloRuntime, cameras: dict[str, CameraRuntime], args: argparse.Namespace, now_s: float) -> None:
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
    if runtime.active_mode == "mock":
        detections = _mock_detections(selected, cam.last_frame, now_s) if cam.last_frame is not None else []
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
                return
            runtime.pending_job = YoloJob(selected, cam.last_frame.copy(), now_s)


def _run_real_yolo(runtime: YoloRuntime, job: YoloJob) -> None:
    try:
        t0 = time.perf_counter()
        detections = runtime.engine.infer(job.frame) if runtime.engine is not None else []
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        engine_fps = getattr(runtime.engine, "last_fps", None) if runtime.engine is not None else None
        with runtime.lock:
            state = runtime.camera_states[job.camera_key]
            state.detections = sorted(detections, key=lambda det: det.confidence, reverse=True)[:MAX_DETECTIONS_PER_CAMERA]
            state.updated_s = time.monotonic()
            state.last_inference_ms = elapsed_ms
            runtime.inferences_total += 1
            runtime.inferences_window += 1
            runtime.model_fps = float(engine_fps) if engine_fps else (1000.0 / elapsed_ms if elapsed_ms > 0 else 0.0)
    except Exception as exc:
        now_s = time.monotonic()
        if now_s - runtime.last_warning_s >= 1.0:
            LOGGER.warning("YOLO inference failed for %s; keeping previous detections: %s", job.camera_key, exc)
            runtime.last_warning_s = now_s


def _mock_detections(camera_key: str, frame: np.ndarray | None, now_s: float) -> list[Detection]:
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
    box_h = height * (0.28 if class_name == "person" else 0.20)
    dets = [
        Detection(
            class_id=0,
            class_name=class_name,
            confidence=0.72 + 0.16 * abs(math.sin(t)),
            x1=max(0.0, cx - box_w / 2.0),
            y1=max(0.0, cy - box_h / 2.0),
            x2=min(float(width - 1), cx + box_w / 2.0),
            y2=min(float(height - 1), cy + box_h / 2.0),
            distance_m=None,
        )
    ]
    if camera_key == "front" and int(t) % 7 in (0, 1):
        dets.append(Detection(2, "car", 0.68, width * 0.70, height * 0.48, width * 0.86, height * 0.70, None))
    return dets


def _visible_detections_by_camera(runtime: YoloRuntime, now_s: float, ttl_s: float) -> dict[str, list[Detection]]:
    result: dict[str, list[Detection]] = {}
    with runtime.lock:
        for key, state in runtime.camera_states.items():
            if not state.enabled or now_s - state.updated_s > ttl_s:
                result[key] = []
            else:
                result[key] = list(state.detections)
    return result


def compute_risk_state(summary: LidarSectorSummary, detections: dict[str, list[Detection]], warn_mm: float, danger_mm: float) -> RiskState:
    distances = {
        "FRONT": _mm_float(summary.front_min_m),
        "LEFT": _mm_float(summary.left_min_m),
        "RIGHT": _mm_float(summary.right_min_m),
        "BACK": _mm_float(summary.rear_min_m),
    }
    valid_distances = {sector: value for sector, value in distances.items() if value is not None}
    active_sector = min(valid_distances, key=valid_distances.get) if valid_distances else "UNKNOWN"
    nearest_mm = _mm_float(summary.nearest_distance_m)

    if nearest_mm is None:
        base_status = "UNKNOWN"
        base_score = 30
    elif nearest_mm <= danger_mm:
        base_status = "DANGER"
        base_score = 90
    elif nearest_mm <= warn_mm:
        base_status = "WARNING"
        span = max(1.0, warn_mm - danger_mm)
        base_score = int(84 - (nearest_mm - danger_mm) / span * 34)
    else:
        base_status = "SAFE"
        base_score = 20

    high_objects = _high_risk_objects(detections)
    object_detected = bool(high_objects)
    object_summary = _object_summary(high_objects)
    sector_has_object = _sector_has_object(active_sector, high_objects)

    status = base_status
    score = base_score
    secondary = ""
    if base_status == "DANGER":
        primary = "LiDAR close + object detected" if object_detected else "LiDAR close obstacle"
        score = max(score, 92 if object_detected else 88)
    elif base_status == "WARNING":
        if sector_has_object:
            status = "DANGER"
            primary = "Object in warning range"
            score = 88
        else:
            primary = "LiDAR warning distance"
            score = max(score, 62)
    elif base_status == "SAFE":
        if object_detected:
            primary = "Route clear with object detected"
            secondary = "OBJECT DETECTED"
            score = max(score, 35)
        else:
            primary = "Route clear"
    else:
        if object_detected:
            status = "WARNING"
            primary = "LiDAR unknown + object detected"
            score = 58
        else:
            primary = "LiDAR waiting"

    nearest_text = "n/a" if nearest_mm is None else f"{int(round(nearest_mm))} mm"
    if base_status in {"DANGER", "WARNING"}:
        secondary = f"Nearest {nearest_text} at {active_sector}"
    action = {"SAFE": "ROUTE CLEAR", "WARNING": "SLOW DOWN / CHECK SIDE", "DANGER": "BRAKE / AVOID", "UNKNOWN": "SENSOR WAITING"}[status]
    return RiskState(status, primary, secondary, active_sector, object_detected, object_summary, int(score), action)


def _high_risk_objects(detections: dict[str, list[Detection]]) -> list[tuple[str, Detection]]:
    objects: list[tuple[str, Detection]] = []
    for key in CAMERA_ORDER:
        for det in detections.get(key, []):
            if det.class_name in HIGH_RISK_CLASSES:
                objects.append((key, det))
    objects.sort(key=lambda item: item[1].confidence, reverse=True)
    return objects


def _object_summary(objects: list[tuple[str, Detection]]) -> str:
    if not objects:
        return "none"
    key, det = objects[0]
    return f"{det.class_name} {CAMERA_SECTORS.get(key, key.upper())} {det.confidence:.2f}"


def _sector_has_object(active_sector: str, objects: list[tuple[str, Detection]]) -> bool:
    cameras_for_sector = {
        "FRONT": {"front"},
        "LEFT": {"left"},
        "RIGHT": {"right"},
        "BACK": {"left", "right"},
        "UNKNOWN": set(),
    }.get(active_sector, set())
    return any(key in cameras_for_sector for key, _ in objects)


def render_console(
    cameras: dict[str, CameraRuntime],
    lidar_runtime: LidarRuntime,
    point_history: deque[tuple[float, LidarPoint]],
    summary: LidarSectorSummary,
    detections: dict[str, list[Detection]],
    risk: RiskState,
    yolo: YoloRuntime,
    args: argparse.Namespace,
) -> np.ndarray:
    w = int(args.canvas_width)
    h = int(args.canvas_height)
    canvas = np.zeros((h, w, 3), dtype=np.uint8)
    canvas[:] = COLORS["bg"]
    status_color = STATUS_COLOR.get(risk.status, COLORS["unknown"])

    _draw_header(canvas, risk, yolo, lidar_runtime)
    front_rect = (20, 100, 980, 550)
    right_rect = (1020, 100, 560, 550)
    rear_y = 670
    info_rect = (1020, 670, 560, 210)
    _draw_camera_card(canvas, cameras["front"], detections.get("front", []), front_rect, yolo, main=True)
    _draw_situation_panel(canvas, right_rect, point_history, summary, risk, args, lidar_runtime)
    _draw_camera_card(canvas, cameras["left"], detections.get("left", []), (20, rear_y, 480, 210), yolo, main=False)
    _draw_camera_card(canvas, cameras["right"], detections.get("right", []), (520, rear_y, 480, 210), yolo, main=False)
    _draw_system_panel(canvas, info_rect, cameras, lidar_runtime, detections, yolo, args)
    _panel_border(canvas, 2, 2, w - 4, h - 4, status_color, 4 if risk.status in {"DANGER", "WARNING"} else 2)
    cv2.putText(canvas, "q / Q / Esc exit", (w - 190, h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.46, COLORS["muted"], 1, cv2.LINE_AA)
    return canvas


def _draw_header(canvas: np.ndarray, risk: RiskState, yolo: YoloRuntime, lidar_runtime: LidarRuntime) -> None:
    w = canvas.shape[1]
    color = STATUS_COLOR.get(risk.status, COLORS["unknown"])
    cv2.rectangle(canvas, (0, 0), (w - 1, 80), COLORS["panel"], -1)
    cv2.line(canvas, (0, 79), (w - 1, 79), color, 2, cv2.LINE_AA)
    cv2.putText(canvas, "VisionGuard", (24, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.0, COLORS["text"], 2, cv2.LINE_AA)
    cv2.putText(canvas, "AI Helmet Situation Awareness", (26, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.52, COLORS["muted"], 1, cv2.LINE_AA)
    cv2.putText(canvas, "THREE-CAM + LiDAR + YOLO", (560, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (210, 225, 235), 2, cv2.LINE_AA)
    mode = f"YOLO {yolo.display_mode} {yolo.device}   LiDAR {'REAL' if lidar_runtime.opened else 'WAITING'}"
    cv2.putText(canvas, mode, (1020, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.50, COLORS["muted"], 1, cv2.LINE_AA)
    cv2.rectangle(canvas, (1365, 14), (1570, 66), color, 2, cv2.LINE_AA)
    text_size, _ = cv2.getTextSize(risk.status, cv2.FONT_HERSHEY_SIMPLEX, 0.88, 2)
    cv2.putText(canvas, risk.status, (1365 + (205 - text_size[0]) // 2, 49), cv2.FONT_HERSHEY_SIMPLEX, 0.88, color, 2, cv2.LINE_AA)


def _draw_camera_card(canvas: np.ndarray, cam: CameraRuntime, dets: list[Detection], rect: tuple[int, int, int, int], yolo: YoloRuntime, *, main: bool) -> None:
    x, y, w, h = rect
    _fill_panel(canvas, rect)
    cv2.putText(canvas, f"{cam.name} {cam.device}", (x + 14, y + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.56, COLORS["text"], 2, cv2.LINE_AA)
    yolo_text = f"YOLO: {yolo.display_mode}" if yolo.camera_states.get(cam.key, YoloCameraState(cam.key)).enabled else "YOLO: DISABLED"
    cv2.putText(canvas, yolo_text, (x + 14, y + 49), cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLORS["cyan"], 1, cv2.LINE_AA)
    cv2.putText(canvas, f"det={len(dets)} fps={yolo.fps:.1f}", (x + 180, y + 49), cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLORS["muted"], 1, cv2.LINE_AA)
    if dets:
        top = max(dets, key=lambda det: det.confidence)
        cv2.putText(canvas, f"target: {top.class_name} {top.confidence:.2f}", (x + 330, y + 49), cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLORS["text"], 1, cv2.LINE_AA)

    image_rect = (x + 10, y + 60, w - 20, h - 70)
    frame_area, meta = _draw_camera_image(canvas, cam, image_rect)
    if meta is not None:
        _draw_detections(canvas, dets, meta)
    _panel_border(canvas, x, y, w, h, COLORS["line"], 1)
    if main:
        cv2.putText(canvas, "FRONT SITUATION", (x + w - 210, y + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.48, COLORS["muted"], 1, cv2.LINE_AA)


def _draw_camera_image(canvas: np.ndarray, cam: CameraRuntime, rect: tuple[int, int, int, int]) -> tuple[tuple[int, int, int, int], DrawMeta | None]:
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w - 1, y + h - 1), (0, 0, 0), -1)
    if cam.last_frame is None:
        text = "CAMERA LOST"
        size, _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.9, 2)
        cv2.putText(canvas, text, (x + (w - size[0]) // 2, y + h // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.9, COLORS["danger"], 2, cv2.LINE_AA)
        return rect, None
    frame = cam.last_frame
    src_h, src_w = frame.shape[:2]
    scale = min(w / max(1, src_w), h / max(1, src_h))
    draw_w = max(1, int(round(src_w * scale)))
    draw_h = max(1, int(round(src_h * scale)))
    resized = cv2.resize(frame, (draw_w, draw_h), interpolation=cv2.INTER_AREA)
    draw_x = x + (w - draw_w) // 2
    draw_y = y + (h - draw_h) // 2
    canvas[draw_y:draw_y + draw_h, draw_x:draw_x + draw_w] = resized
    return rect, DrawMeta(src_w, src_h, scale, draw_x, draw_y, draw_w, draw_h)


def _draw_detections(canvas: np.ndarray, detections: list[Detection], meta: DrawMeta) -> None:
    for det in detections[:MAX_DETECTIONS_PER_CAMERA]:
        x1 = int(round(meta.draw_x + det.x1 * meta.scale))
        y1 = int(round(meta.draw_y + det.y1 * meta.scale))
        x2 = int(round(meta.draw_x + det.x2 * meta.scale))
        y2 = int(round(meta.draw_y + det.y2 * meta.scale))
        x1 = int(np.clip(x1, meta.draw_x, meta.draw_x + meta.draw_w - 1))
        x2 = int(np.clip(x2, meta.draw_x, meta.draw_x + meta.draw_w - 1))
        y1 = int(np.clip(y1, meta.draw_y, meta.draw_y + meta.draw_h - 1))
        y2 = int(np.clip(y2, meta.draw_y, meta.draw_y + meta.draw_h - 1))
        if x2 <= x1 or y2 <= y1:
            continue
        color = COLORS["cyan"] if det.class_name in HIGH_RISK_CLASSES else COLORS["safe"]
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2, cv2.LINE_AA)
        label = f"{det.class_name} {det.confidence:.2f}"
        size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        cv2.rectangle(canvas, (x1, max(0, y1 - size[1] - 8)), (x1 + size[0] + 8, y1), (0, 0, 0), -1)
        cv2.putText(canvas, label, (x1 + 4, y1 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)


def _draw_situation_panel(
    canvas: np.ndarray,
    rect: tuple[int, int, int, int],
    point_history: deque[tuple[float, LidarPoint]],
    summary: LidarSectorSummary,
    risk: RiskState,
    args: argparse.Namespace,
    lidar_runtime: LidarRuntime,
) -> None:
    x, y, w, h = rect
    _fill_panel(canvas, rect)
    radar = _render_radar([point for _, point in point_history], summary, risk.status, args, lidar_runtime, size=320)
    canvas[y + 20:y + 340, x + 20:x + 340] = radar
    _draw_risk_card(canvas, (x + 355, y + 20, w - 375, 320), risk, summary)
    _draw_distance_card(canvas, (x + 20, y + 360, w - 40, h - 380), summary, args)
    _panel_border(canvas, x, y, w, h, COLORS["line"], 1)


def _render_radar(points: Iterable[LidarPoint], summary: LidarSectorSummary, status: str, args: argparse.Namespace, lidar_runtime: LidarRuntime, *, size: int) -> np.ndarray:
    radar = np.zeros((size, size, 3), dtype=np.uint8)
    radar[:] = (4, 7, 10)
    center = size // 2
    px_per_m = (size * 0.42) / MAX_RADAR_M
    for meters in (1, 2, 3):
        radius = int(round(meters * px_per_m))
        cv2.circle(radar, (center, center), radius, (72, 82, 90), 1, cv2.LINE_AA)
        cv2.putText(radar, f"{meters}m", (center + radius + 3, center - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.34, COLORS["muted"], 1, cv2.LINE_AA)
    for angle, label, offset in ((0, "FRONT", (-30, 14)), (90, "LEFT", (10, 5)), (180, "BACK", (-25, -8)), (270, "RIGHT", (-58, 5))):
        end = _project_radar(angle, MAX_RADAR_M, center, px_per_m)
        cv2.line(radar, (center, center), end, (82, 95, 104), 1, cv2.LINE_AA)
        lx, ly = _project_radar(angle, MAX_RADAR_M * 1.05, center, px_per_m)
        cv2.putText(radar, label, (lx + offset[0], ly + offset[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.38, COLORS["muted"], 1, cv2.LINE_AA)
    for point in points:
        if not point.valid or point.distance_m <= 0 or point.distance_m > MAX_RADAR_M:
            continue
        mm = point.distance_m * 1000.0
        color = COLORS["safe"]
        if mm <= args.danger_mm:
            color = COLORS["danger"]
        elif mm <= args.warn_mm:
            color = COLORS["warning"]
        cv2.circle(radar, _project_radar(point.angle_deg, point.distance_m, center, px_per_m), 2, color, -1, cv2.LINE_AA)
    cv2.circle(radar, (center, center), 6, COLORS["text"], -1, cv2.LINE_AA)
    cv2.arrowedLine(radar, (center, center), _project_radar(0, 0.34, center, px_per_m), COLORS["text"], 2, cv2.LINE_AA, tipLength=0.35)
    cv2.putText(radar, "LiDAR 360", (12, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.58, COLORS["text"], 2, cv2.LINE_AA)
    if summary.nearest_distance_m is None:
        cv2.putText(radar, "LiDAR WAITING", (75, center), cv2.FONT_HERSHEY_SIMPLEX, 0.50, COLORS["unknown"], 2, cv2.LINE_AA)
    else:
        cv2.putText(radar, f"{_mm(summary.nearest_distance_m)} mm", (108, size - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.52, STATUS_COLOR.get(status, COLORS["unknown"]), 2, cv2.LINE_AA)
    cv2.putText(radar, f"pkt {lidar_runtime.lidar.packets_received}", (12, size - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.36, COLORS["muted"], 1, cv2.LINE_AA)
    _panel_border(radar, 0, 0, size, size, STATUS_COLOR.get(status, COLORS["unknown"]), 2)
    return radar


def _project_radar(angle_deg: float, distance_m: float, center: int, px_per_m: float) -> tuple[int, int]:
    angle = np.deg2rad(float(angle_deg) % 360.0)
    distance = min(MAX_RADAR_M, max(0.0, float(distance_m)))
    return center - int(round(np.sin(angle) * distance * px_per_m)), center - int(round(np.cos(angle) * distance * px_per_m))


def _draw_risk_card(canvas: np.ndarray, rect: tuple[int, int, int, int], risk: RiskState, summary: LidarSectorSummary) -> None:
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w - 1, y + h - 1), COLORS["panel2"], -1)
    color = STATUS_COLOR.get(risk.status, COLORS["unknown"])
    cv2.putText(canvas, "RISK ANALYSIS", (x + 12, y + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.52, COLORS["text"], 2, cv2.LINE_AA)
    cv2.putText(canvas, f"RISK: {risk.status}", (x + 12, y + 62), cv2.FONT_HERSHEY_SIMPLEX, 0.58, color, 2, cv2.LINE_AA)
    lines = [
        f"Score: {risk.risk_score}/100",
        f"Reason: {risk.primary_reason}",
        f"LiDAR: {_mm(summary.nearest_distance_m)} mm",
        f"Sector: {risk.active_sector}",
        f"Object: {risk.object_summary}",
        f"Action: {risk.action}",
    ]
    yy = y + 94
    for line in lines:
        for chunk in _wrap_text(line, 23):
            cv2.putText(canvas, chunk, (x + 12, yy), cv2.FONT_HERSHEY_SIMPLEX, 0.41, COLORS["text"], 1, cv2.LINE_AA)
            yy += 22
    _panel_border(canvas, x, y, w, h, color, 1)


def _draw_distance_card(canvas: np.ndarray, rect: tuple[int, int, int, int], summary: LidarSectorSummary, args: argparse.Namespace) -> None:
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w - 1, y + h - 1), COLORS["panel2"], -1)
    cv2.putText(canvas, "DIRECTION DISTANCE", (x + 14, y + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.52, COLORS["text"], 2, cv2.LINE_AA)
    values = [("FRONT", summary.front_min_m), ("LEFT", summary.left_min_m), ("RIGHT", summary.right_min_m), ("BACK", summary.rear_min_m)]
    col_w = w // 4
    for idx, (label, value) in enumerate(values):
        mm = _mm_float(value)
        color = _distance_color(mm, args.warn_mm, args.danger_mm)
        xx = x + idx * col_w + 14
        cv2.putText(canvas, label, (xx, y + 70), cv2.FONT_HERSHEY_SIMPLEX, 0.48, COLORS["muted"], 1, cv2.LINE_AA)
        cv2.putText(canvas, "n/a" if mm is None else f"{int(round(mm))}", (xx, y + 108), cv2.FONT_HERSHEY_SIMPLEX, 0.78, color, 2, cv2.LINE_AA)
        cv2.putText(canvas, "mm", (xx, y + 135), cv2.FONT_HERSHEY_SIMPLEX, 0.42, COLORS["muted"], 1, cv2.LINE_AA)
    _panel_border(canvas, x, y, w, h, COLORS["line"], 1)


def _draw_system_panel(
    canvas: np.ndarray,
    rect: tuple[int, int, int, int],
    cameras: dict[str, CameraRuntime],
    lidar_runtime: LidarRuntime,
    detections: dict[str, list[Detection]],
    yolo: YoloRuntime,
    args: argparse.Namespace,
) -> None:
    x, y, w, h = rect
    _fill_panel(canvas, rect)
    cv2.putText(canvas, "SYSTEM TELEMETRY", (x + 14, y + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.55, COLORS["text"], 2, cv2.LINE_AA)
    lines = [
        f"FPS front={cameras['front'].fps:.1f} left={cameras['left'].fps:.1f} right={cameras['right'].fps:.1f} yolo={yolo.fps:.1f}",
        f"LiDAR packets={lidar_runtime.packets_window}/s total={lidar_runtime.lidar.packets_received}",
        f"LiDAR points={lidar_runtime.points_window}/s total={lidar_runtime.lidar.points_received} bytes={lidar_runtime.lidar.bytes_received}",
        f"YOLO cameras={','.join(yolo.enabled_cameras) or 'none'}",
        f"Det front={len(detections.get('front', []))} left={len(detections.get('left', []))} right={len(detections.get('right', []))}",
        f"USB {args.front}  {args.left}  {args.right}  {args.lidar_port}",
    ]
    yy = y + 60
    for line in lines:
        cv2.putText(canvas, line[:82], (x + 14, yy), cv2.FONT_HERSHEY_SIMPLEX, 0.43, COLORS["text"], 1, cv2.LINE_AA)
        yy += 24
    _panel_border(canvas, x, y, w, h, COLORS["line"], 1)


def _fill_panel(canvas: np.ndarray, rect: tuple[int, int, int, int]) -> None:
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w - 1, y + h - 1), COLORS["panel"], -1)


def _panel_border(canvas: np.ndarray, x: int, y: int, w: int, h: int, color: tuple[int, int, int], thickness: int) -> None:
    cv2.rectangle(canvas, (x, y), (x + w - 1, y + h - 1), color, thickness, cv2.LINE_AA)


def _distance_color(mm: float | None, warn_mm: float, danger_mm: float) -> tuple[int, int, int]:
    if mm is None:
        return COLORS["unknown"]
    if mm <= danger_mm:
        return COLORS["danger"]
    if mm <= warn_mm:
        return COLORS["warning"]
    return COLORS["safe"]


def _wrap_text(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if len(trial) <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def _scale_for_display(canvas: np.ndarray, scale: float) -> np.ndarray:
    display_scale = max(0.1, float(scale))
    if abs(display_scale - 1.0) <= 1e-3:
        return canvas
    h, w = canvas.shape[:2]
    return cv2.resize(canvas, (max(1, int(round(w * display_scale))), max(1, int(round(h * display_scale)))), interpolation=cv2.INTER_AREA)


def _log_status(
    cameras: dict[str, CameraRuntime],
    lidar_runtime: LidarRuntime,
    summary: LidarSectorSummary,
    detections: dict[str, list[Detection]],
    risk: RiskState,
    yolo: YoloRuntime,
) -> None:
    LOGGER.info(
        "timestamp=%.3f status=%s risk_score=%d reason=%s action=%s front_fps=%.1f left_fps=%.1f right_fps=%.1f yolo_mode=%s yolo_device=%s yolo_cameras=%s yolo_fps=%.1f front_det=%d left_det=%d right_det=%d nearest_mm=%s front_mm=%s left_mm=%s right_mm=%s back_mm=%s lidar_packets=%d lidar_points=%d",
        time.time(),
        risk.status,
        risk.risk_score,
        risk.primary_reason,
        risk.action,
        cameras["front"].fps,
        cameras["left"].fps,
        cameras["right"].fps,
        yolo.display_mode,
        yolo.device,
        ",".join(yolo.enabled_cameras) or "none",
        yolo.fps,
        len(detections.get("front", [])),
        len(detections.get("left", [])),
        len(detections.get("right", [])),
        _mm(summary.nearest_distance_m),
        _mm(summary.front_min_m),
        _mm(summary.left_min_m),
        _mm(summary.right_min_m),
        _mm(summary.rear_min_m),
        lidar_runtime.packets_window,
        lidar_runtime.points_window,
    )


def _mm_float(value_m: float | None) -> float | None:
    return None if value_m is None else float(value_m) * 1000.0


def _mm(value_m: float | None) -> str:
    return "n/a" if value_m is None else str(int(round(value_m * 1000.0)))


if __name__ == "__main__":
    raise SystemExit(main())
