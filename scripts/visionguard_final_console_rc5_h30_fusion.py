#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import importlib.util
import logging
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
from visionguard.lidar.types import LidarPoint, LidarSectorSummary
from visionguard.types import Detection
from visionguard.yolo.openvino_yolo import LetterboxMeta, OpenVINOYOLO
from visionguard.imu.h30_adapter import DEFAULT_H30_YIS_BAUD, DEFAULT_H30_YIS_PORT, H30Pose, H30PoseAdapter, pose_from_frame
from visionguard.fusion.h30_pose_risk import H30PoseRiskEvaluator, H30PoseRiskResult, fuse_h30_with_base_status

BASE_HUD_PATH = ROOT / "scripts" / "visionguard_hud_threecam_lidar.py"
LOGGER = logging.getLogger("visionguard_final_console_rc5_h30_fusion")

FOURCC = "MJPG"
DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
DEFAULT_FPS = 30

CANVAS_W = 1280
CANVAS_H = 1080
STATUS_H = 80
FRONT_H = 640
LOWER_Y = STATUS_H + FRONT_H
LOWER_H = 300
INFO_Y = LOWER_Y + LOWER_H

REAR_W = 470
REAR_H = 264
REAR_Y = LOWER_Y + (LOWER_H - REAR_H) // 2
LEFT_X = 16
RIGHT_X = LEFT_X + REAR_W + 12
RADAR_SIZE = 300
RADAR_X = RIGHT_X + REAR_W + 12
RADAR_Y = LOWER_Y

WINDOW_NAME = "VisionGuard RC5 - H30 Shadow/Fusion Console"
MAX_RADAR_M = 3.0
MAX_DETECTIONS = 30
OBJECT_CLASSES = {"person", "bicycle", "car", "motorcycle", "bus", "truck"}
DISPLAY_ALLOWED_CLASSES = OBJECT_CLASSES | {"traffic light", "stop sign"}

STATUS_COLORS = {
    "SAFE": (40, 220, 90),
    "WARNING": (0, 220, 255),
    "DANGER": (40, 40, 235),
    "UNKNOWN": (150, 160, 170),
}


@dataclass
class YoloRuntime:
    requested_mode: str
    active_mode: str = "off"
    display_mode: str = "OFF"
    device: str = "CPU"
    model_path: Path | None = None
    labels_source: str = ""
    engine: OpenVINOYOLO | None = None
    detections: list[Detection] = None  # type: ignore[assignment]
    frame_counter: int = 0
    inferences_total: int = 0
    inferences_window: int = 0
    fps: float = 0.0
    model_fps: float = 0.0
    last_inference_ms: float | None = None
    last_warning_s: float = 0.0
    load_error: str = ""
    lock: Any = field(default_factory=threading.Lock)
    stop_event: Any = field(default_factory=threading.Event)
    worker_thread: threading.Thread | None = None
    pending_frame: np.ndarray | None = None

    def __post_init__(self) -> None:
        if self.detections is None:
            self.detections = []


@dataclass
class H30Runtime:
    enabled: bool = False
    display_only: bool = True
    fusion_enabled: bool = False
    alert_enabled: bool = False
    port: str = DEFAULT_H30_YIS_PORT
    baud: int = DEFAULT_H30_YIS_BAUD
    adapter: H30PoseAdapter | None = None
    pose: H30Pose | None = None
    status: str = "OFF"
    record_enabled: bool = False
    shadow_risk_enabled: bool = False
    evaluator: H30PoseRiskEvaluator | None = None
    risk: H30PoseRiskResult | None = None
    record_path: Path | None = None
    record_file: Any = None
    record_writer: Any = None
    samples_recorded: int = 0
    serial_opened: bool = False
    frames_seen: int = 0
    valid_frames: int = 0
    invalid_frames: int = 0
    unavailable_count: int = 0
    last_update_s: float = 0.0
    last_warning_s: float = 0.0
    error: str = ""

    @property
    def valid_rate(self) -> float:
        return self.valid_frames / self.frames_seen if self.frames_seen else 0.0


@dataclass(frozen=True)
class CoverMeta:
    src_w: int
    src_h: int
    scale: float
    crop_x: int
    crop_y: int
    panel_w: int
    panel_h: int


def main() -> int:
    parser = argparse.ArgumentParser(description="VisionGuard RC5 H30 display/record/shadow-risk/fusion experimental console.")
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default="/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0")
    parser.add_argument("--lidar-baud", "--baud", dest="lidar_baud", type=int, default=230400)
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS)
    parser.add_argument("--display-scale", type=float, default=0.75)
    parser.add_argument("--min-distance-mm", type=float, default=250.0)
    parser.add_argument("--warn-mm", type=float, default=1000.0)
    parser.add_argument("--danger-mm", type=float, default=500.0)
    parser.add_argument("--angle-offset-deg", type=float, default=0.0)
    parser.add_argument("--headless", action="store_true", help="Print HUD status logs without opening an OpenCV window.")
    parser.add_argument("--seconds", type=float, default=0.0, help="0 runs until q/Q/Esc/Ctrl+C; >0 auto-exits after N seconds.")
    parser.add_argument("--yolo-mode", choices=("off", "mock", "real", "auto"), default="auto")
    parser.add_argument("--yolo-device", choices=("CPU", "GPU", "NPU", "AUTO"), default="CPU")
    parser.add_argument("--yolo-model", default="", help="Optional ONNX or OpenVINO IR .xml model path.")
    parser.add_argument("--yolo-conf", type=float, default=0.35)
    parser.add_argument("--yolo-iou", type=float, default=0.45)
    parser.add_argument("--yolo-imgsz", type=int, default=640)
    parser.add_argument("--yolo-every-n", type=int, default=3)
    parser.add_argument("--prefer-int8", action="store_true", help="Accepted for RC compatibility; model loading is unchanged here.")
    parser.add_argument("--yolo-cameras", default="front", help="Accepted for RC compatibility; this HUD still runs YOLO on front only.")
    parser.add_argument("--class-profile", default="riding", help="Accepted for RC compatibility; YOLO filtering is unchanged here.")
    parser.add_argument("--enable-h30-ui", action="store_true", help="Display H30 pose overlay; disabled by default.")
    parser.add_argument("--enable-h30-record", action="store_true", help="Record H30 pose/risk samples to recordings/h30_rc5.")
    parser.add_argument("--enable-h30-shadow-risk", action="store_true", help="Compute H30 pitch/roll shadow risk without changing final risk.")
    parser.add_argument("--enable-h30-fusion", action="store_true", help="Explicitly allow H30 pitch/roll pose risk into final risk score.")
    parser.add_argument("--enable-h30-alerts", action="store_true", help="Mark H30 alerts as allowed; no hardware alert is controlled by RC5.")
    parser.add_argument("--h30-port", default=DEFAULT_H30_YIS_PORT)
    parser.add_argument("--h30-baud", type=int, default=DEFAULT_H30_YIS_BAUD)
    parser.add_argument("--h30-display-only", action="store_true", default=True, help="H30 display flag; yaw remains display-only.")
    parser.add_argument("--h30-warn-deg", type=float, default=25.0)
    parser.add_argument("--h30-danger-deg", type=float, default=45.0)
    parser.add_argument("--h30-debounce-seconds", type=float, default=0.5)
    parser.add_argument("--record-dir", default="recordings/h30_rc5")
    parser.add_argument("--session-name", default="")
    parser.add_argument("--show-lidar-debug", action="store_true", help="Display LiDAR debug values without changing risk logic.")
    args = parser.parse_args()

    _setup_logging()
    base_hud = _load_base_hud()

    show_window = not args.headless
    if show_window and not base_hud._has_display():
        LOGGER.warning("No DISPLAY/WAYLAND_DISPLAY detected. Falling back to headless mode to avoid OpenCV window crashes.")
        show_window = False

    yolo_runtime = _initialize_yolo(args)
    h30_runtime = _initialize_h30(args)
    LOGGER.info("H30_ENABLED=%s H30_SERIAL_OPENED=%s H30_DISPLAY_ONLY=%s H30_RECORD_ENABLED=%s H30_SHADOW_RISK=%s H30_FUSION_ENABLED=%s H30_ALERT_ENABLED=%s", h30_runtime.enabled, h30_runtime.serial_opened, h30_runtime.display_only, h30_runtime.record_enabled, h30_runtime.shadow_risk_enabled, h30_runtime.fusion_enabled, h30_runtime.alert_enabled)
    if args.yolo_mode == "real" and yolo_runtime.active_mode != "real":
        LOGGER.error("YOLO real mode failed: %s", yolo_runtime.load_error or "model unavailable")
        return 1

    cameras = [
        base_hud.CameraRuntime("front_main", "FRONT_MAIN", args.front),
        base_hud.CameraRuntime("rear_left", "REAR_LEFT", args.left),
        base_hud.CameraRuntime("rear_right", "REAR_RIGHT", args.right),
    ]
    lidar_runtime = base_hud.LidarRuntime(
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

    _start_yolo_worker(yolo_runtime)

    LOGGER.info(
        "VisionGuard RC5 start: front=%s left=%s right=%s lidar=%s baud=%d camera=%dx%d@%d %s scale=%.2f headless=%s seconds=%s yolo=%s device=%s model=%s every_n=%d h30_enabled=%s h30_display_only=%s min/warn/danger=%.0f/%.0f/%.0f",
        args.front,
        args.left,
        args.right,
        args.lidar_port,
        args.lidar_baud,
        args.width,
        args.height,
        args.fps,
        FOURCC,
        args.display_scale,
        not show_window,
        "until_exit" if args.seconds <= 0 else f"{args.seconds:.1f}",
        yolo_runtime.display_mode,
        yolo_runtime.device,
        yolo_runtime.model_path or "none",
        max(1, args.yolo_every_n),
        h30_runtime.enabled,
        h30_runtime.display_only,
        args.min_distance_mm,
        args.warn_mm,
        args.danger_mm,
    )

    start_s = time.monotonic()
    last_report_s = start_s
    last_packets_total = 0
    last_points_total = 0
    last_summary = base_hud._empty_summary(args.angle_offset_deg)
    last_status = "UNKNOWN"
    last_note = "LiDAR WAITING"

    try:
        now_s = time.monotonic()
        for cam in cameras:
            base_hud._try_open_camera(cam, args.width, args.height, args.fps, now_s)
        base_hud._try_open_lidar(lidar_runtime, now_s)

        while True:
            now_s = time.monotonic()
            elapsed_s = now_s - start_s
            if args.seconds > 0 and elapsed_s >= args.seconds:
                break

            for cam in cameras:
                base_hud._read_camera(cam, args.width, args.height, args.fps, now_s)

            if cameras[0].last_frame is not None:
                _update_yolo(yolo_runtime, cameras[0].last_frame, args, now_s)

            _update_h30(h30_runtime, now_s)

            base_hud._read_lidar(lidar_runtime, point_history, args.min_distance_mm, now_s)
            base_hud._prune_points(point_history, now_s)

            last_summary = base_hud._summarize_points(lidar_runtime.lidar, point_history, args.angle_offset_deg)
            last_status, last_note = _fused_status(last_summary, yolo_runtime.detections, args.warn_mm, args.danger_mm)
            h30_base_status = last_status
            h30_final_status, h30_final_score, h30_risk_sources = _rc5_final_risk(last_status, h30_runtime)
            if h30_runtime.record_enabled:
                _record_h30_sample(h30_runtime, last_summary, yolo_runtime, h30_base_status, h30_final_status, h30_final_score, h30_risk_sources)

            if show_window:
                canvas = _render_hud(base_hud, cameras, lidar_runtime, point_history, last_summary, h30_final_status if h30_runtime.fusion_enabled else last_status, last_note, yolo_runtime, h30_runtime, args)
                cv2.imshow(WINDOW_NAME, base_hud._scale_for_display(canvas, args.display_scale))
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    LOGGER.info("OpenCV window requested exit")
                    break

            if now_s - last_report_s >= 1.0:
                dt = now_s - last_report_s
                for cam in cameras:
                    cam.fps = cam.frames_window / max(1e-6, dt)
                    cam.frames_window = 0
                with yolo_runtime.lock:
                    yolo_runtime.fps = yolo_runtime.inferences_window / max(1e-6, dt)
                    yolo_runtime.inferences_window = 0
                packets_total = lidar_runtime.lidar.packets_received
                points_total = lidar_runtime.lidar.points_received
                lidar_runtime.packets_window = packets_total - last_packets_total
                lidar_runtime.points_window = points_total - last_points_total
                last_packets_total = packets_total
                last_points_total = points_total
                debug = _lidar_debug([point for _, point in point_history], last_summary, lidar_runtime, args)
                LOGGER.info(
                    "status=%s note=%s base_risk_status=%s final_risk_status=%s final_risk_score=%.2f risk_sources=%s front_fps=%.1f left_fps=%.1f right_fps=%.1f yolo_mode=%s yolo_device=%s yolo_fps=%.1f yolo_model_fps=%.1f yolo_detections=%d h30_status=%s h30_enabled=%s h30_valid_rate=%.3f h30_pitch=%s h30_roll=%s h30_yaw=%s yaw_display_only=%s h30_pose_status=%s h30_pose_score=%.2f h30_pose_reason=%s h30_display_only=%s H30_SHADOW_RISK=%s h30_fusion_enabled=%s h30_alert_enabled=%s nearest_mm=%s front_mm=%s left_mm=%s right_mm=%s back_mm=%s lidar_packets=%d lidar_points=%d total_packets=%d total_points=%d",
                    last_status,
                    last_note,
                    h30_base_status,
                    h30_final_status,
                    h30_final_score,
                    "+".join(h30_risk_sources),
                    cameras[0].fps,
                    cameras[1].fps,
                    cameras[2].fps,
                    yolo_runtime.display_mode,
                    yolo_runtime.device,
                    yolo_runtime.fps,
                    yolo_runtime.model_fps,
                    len(yolo_runtime.detections),
                    h30_runtime.status,
                    h30_runtime.enabled,
                    h30_runtime.valid_rate,
                    _h30_value(h30_runtime.pose.pitch_deg if h30_runtime.pose else None),
                    _h30_value(h30_runtime.pose.roll_deg if h30_runtime.pose else None),
                    _h30_value(h30_runtime.pose.yaw_deg if h30_runtime.pose else None),
                    True,
                    _h30_pose_status(h30_runtime),
                    _h30_pose_score(h30_runtime),
                    _h30_pose_reason(h30_runtime),
                    h30_runtime.display_only,
                    h30_runtime.shadow_risk_enabled,
                    h30_runtime.fusion_enabled,
                    h30_runtime.alert_enabled,
                    base_hud._mm(last_summary.nearest_distance_m),
                    base_hud._mm(last_summary.front_min_m),
                    base_hud._mm(last_summary.left_min_m),
                    base_hud._mm(last_summary.right_min_m),
                    base_hud._mm(last_summary.rear_min_m),
                    lidar_runtime.packets_window,
                    lidar_runtime.points_window,
                    packets_total,
                    points_total,
                )
                if args.show_lidar_debug:
                    LOGGER.info(
                        "lidar_debug lidar_packets=%d lidar_points=%d nearest_mm=%s front_mm=%s left_mm=%s right_mm=%s back_mm=%s closest_angle_deg=%s closest_sector=%s danger_threshold_mm=%s warning_threshold_mm=%s near_point_count=%d red_point_count=%d",
                        debug["lidar_packets"],
                        debug["lidar_points"],
                        debug["nearest_mm"],
                        debug["front_mm"],
                        debug["left_mm"],
                        debug["right_mm"],
                        debug["back_mm"],
                        debug["closest_angle_deg"],
                        debug["closest_sector"],
                        debug["danger_threshold_mm"],
                        debug["warning_threshold_mm"],
                        debug["near_point_count"],
                        debug["red_point_count"],
                    )
                last_report_s = now_s

    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    finally:
        elapsed_s = max(1e-6, time.monotonic() - start_s)
        _stop_yolo_worker(yolo_runtime)
        _close_h30(h30_runtime)
        for cam in cameras:
            base_hud._release_camera(cam)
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
        "VisionGuard RC5 stopped: elapsed=%.1fs status=%s note=%s avg_front_fps=%.1f avg_left_fps=%.1f avg_right_fps=%.1f yolo_mode=%s yolo_fps=%.1f yolo_model_fps=%.1f yolo_detections=%d h30_status=%s h30_enabled=%s h30_valid_rate=%.3f h30_record_enabled=%s h30_samples_recorded=%d h30_display_only=%s h30_shadow_risk=%s h30_fusion_enabled=%s h30_alert_enabled=%s nearest_mm=%s lidar_packets=%d lidar_points=%d bytes=%d",
        elapsed_s,
        last_status,
        last_note,
        cameras[0].frames_total / elapsed_s,
        cameras[1].frames_total / elapsed_s,
        cameras[2].frames_total / elapsed_s,
        yolo_runtime.display_mode,
        yolo_runtime.fps,
        yolo_runtime.model_fps,
        len(yolo_runtime.detections),
        h30_runtime.status,
        h30_runtime.enabled,
        h30_runtime.valid_rate,
        h30_runtime.record_enabled,
        h30_runtime.samples_recorded,
        h30_runtime.display_only,
        h30_runtime.shadow_risk_enabled,
        h30_runtime.fusion_enabled,
        h30_runtime.alert_enabled,
        base_hud._mm(last_summary.nearest_distance_m),
        lidar_runtime.lidar.packets_received,
        lidar_runtime.lidar.points_received,
        lidar_runtime.lidar.bytes_received,
    )
    return 0


def _setup_logging() -> None:
    try:
        setup_logging(load_config())
    except Exception:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", force=True)


def _load_base_hud() -> Any:
    spec = importlib.util.spec_from_file_location("visionguard_base_hud", BASE_HUD_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to import base HUD script: {BASE_HUD_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _initialize_h30(args: argparse.Namespace) -> H30Runtime:
    h30_requested = bool(
        args.enable_h30_ui
        or args.enable_h30_record
        or args.enable_h30_shadow_risk
        or args.enable_h30_fusion
        or args.enable_h30_alerts
    )
    runtime = H30Runtime(
        enabled=h30_requested,
        display_only=True,
        fusion_enabled=bool(args.enable_h30_fusion),
        alert_enabled=bool(args.enable_h30_alerts),
        port=str(args.h30_port),
        baud=int(args.h30_baud),
        status="OFF",
        record_enabled=bool(args.enable_h30_record),
        shadow_risk_enabled=bool(args.enable_h30_shadow_risk or args.enable_h30_fusion),
        evaluator=H30PoseRiskEvaluator(args.h30_warn_deg, args.h30_danger_deg, args.h30_debounce_seconds),
    )
    if not runtime.enabled:
        LOGGER.info("H30 disabled; serial port will not be opened")
        return runtime
    try:
        runtime.adapter = H30PoseAdapter(port=runtime.port, baud=runtime.baud, timeout=0.01)
        runtime.adapter.open()
        time.sleep(0.2)
        runtime.adapter.reset_input_buffer()
        runtime.serial_opened = True
        runtime.status = "H30 WAITING"
        LOGGER.info(
            "H30 enabled read_only=True port=%s baud=%d display_only=%s record_enabled=%s shadow_risk=%s fusion_enabled=%s alert_enabled=%s",
            runtime.port,
            runtime.baud,
            runtime.display_only,
            runtime.record_enabled,
            runtime.shadow_risk_enabled,
            runtime.fusion_enabled,
            runtime.alert_enabled,
        )
        if runtime.record_enabled:
            _open_h30_record(runtime, args)
    except Exception as exc:
        runtime.status = "H30 UNAVAILABLE"
        runtime.error = str(exc)
        runtime.unavailable_count += 1
        runtime.adapter = None
        runtime.serial_opened = False
        LOGGER.warning("H30 unavailable; console continues without H30: %s", exc)
    return runtime

def _update_h30(runtime: H30Runtime, now_s: float) -> None:
    if not runtime.enabled:
        runtime.status = "OFF"
        return
    if runtime.adapter is None:
        runtime.status = "H30 UNAVAILABLE"
        return
    if now_s - runtime.last_update_s < 0.05:
        return
    runtime.last_update_s = now_s
    try:
        frames = runtime.adapter.reader.read_frames(1, timeout_s=0.02, chunk_size=67)
    except Exception as exc:
        runtime.status = "H30 UNAVAILABLE"
        runtime.error = str(exc)
        runtime.unavailable_count += 1
        if now_s - runtime.last_warning_s >= 1.0:
            LOGGER.warning("H30 read failed; HUD continues: %s", exc)
            runtime.last_warning_s = now_s
        return
    if not frames:
        runtime.status = "H30 UNAVAILABLE"
        runtime.unavailable_count += 1
        return
    pose = pose_from_frame(frames[-1])
    runtime.pose = pose
    runtime.frames_seen += 1
    if pose.valid:
        runtime.valid_frames += 1
        runtime.status = "H30 OK"
    else:
        runtime.invalid_frames += 1
        runtime.status = "H30 INVALID"
    if runtime.evaluator is not None and runtime.shadow_risk_enabled:
        runtime.risk = runtime.evaluator.evaluate(
            pitch_deg=pose.pitch_deg,
            roll_deg=pose.roll_deg,
            yaw_deg=pose.yaw_deg,
            valid=pose.valid,
            accel_norm=pose.accel_norm,
            quat_norm=pose.quat_norm,
            timestamp_s=pose.timestamp,
            fusion_allowed=runtime.fusion_enabled,
            alert_allowed=runtime.alert_enabled,
        )


def _close_h30(runtime: H30Runtime) -> None:
    if runtime.adapter is not None:
        try:
            runtime.adapter.close()
        except Exception as exc:
            LOGGER.debug("Ignoring H30 close error: %s", exc)
    runtime.adapter = None
    runtime.serial_opened = False
    if runtime.record_file is not None:
        try:
            runtime.record_file.close()
        except Exception as exc:
            LOGGER.debug("Ignoring H30 record close error: %s", exc)
        runtime.record_file = None
        runtime.record_writer = None


def _open_h30_record(runtime: H30Runtime, args: argparse.Namespace) -> None:
    record_dir = Path(args.record_dir)
    if not record_dir.is_absolute():
        record_dir = ROOT / record_dir
    record_dir.mkdir(parents=True, exist_ok=True)
    session = args.session_name.strip() or time.strftime("rc5_h30_%Y%m%d_%H%M%S")
    runtime.record_path = record_dir / f"{session}.csv"
    fields = _record_fields()
    runtime.record_file = runtime.record_path.open("w", newline="", encoding="utf-8")
    runtime.record_writer = csv.DictWriter(runtime.record_file, fieldnames=fields)
    runtime.record_writer.writeheader()
    LOGGER.info("H30_RECORD_ENABLED=True path=%s", runtime.record_path)


def _record_fields() -> list[str]:
    return [
        "timestamp_ns", "timestamp_s", "h30_valid", "h30_pitch_deg", "h30_roll_deg", "h30_yaw_deg",
        "h30_accel_x", "h30_accel_y", "h30_accel_z", "h30_accel_norm",
        "h30_gyro_x", "h30_gyro_y", "h30_gyro_z",
        "h30_quat_w", "h30_quat_x", "h30_quat_y", "h30_quat_z", "h30_quat_norm",
        "h30_pose_status", "h30_pose_score", "h30_pose_reason",
        "h30_fusion_enabled", "h30_alert_enabled",
        "base_risk_status", "base_risk_score", "final_risk_status", "final_risk_score", "risk_sources",
        "lidar_nearest_mm", "lidar_front_mm", "lidar_left_mm", "lidar_right_mm", "lidar_back_mm",
        "yolo_detections_count",
    ]


def _record_h30_sample(runtime: H30Runtime, summary: LidarSectorSummary, yolo: YoloRuntime, base_status: str, final_status: str, final_score: float, risk_sources: list[str]) -> None:
    if runtime.record_writer is None or runtime.pose is None:
        return
    pose = runtime.pose
    risk = runtime.risk
    accel = pose.accel_xyz or (None, None, None)
    gyro = pose.gyro_xyz or (None, None, None)
    quat = pose.quaternion or (None, None, None, None)
    row = {
        "timestamp_ns": int(pose.timestamp * 1_000_000_000),
        "timestamp_s": f"{pose.timestamp:.6f}",
        "h30_valid": pose.valid,
        "h30_pitch_deg": _csv_value(pose.pitch_deg),
        "h30_roll_deg": _csv_value(pose.roll_deg),
        "h30_yaw_deg": _csv_value(pose.yaw_deg),
        "h30_accel_x": _csv_value(accel[0]), "h30_accel_y": _csv_value(accel[1]), "h30_accel_z": _csv_value(accel[2]),
        "h30_accel_norm": _csv_value(pose.accel_norm),
        "h30_gyro_x": _csv_value(gyro[0]), "h30_gyro_y": _csv_value(gyro[1]), "h30_gyro_z": _csv_value(gyro[2]),
        "h30_quat_w": _csv_value(quat[0]), "h30_quat_x": _csv_value(quat[1]), "h30_quat_y": _csv_value(quat[2]), "h30_quat_z": _csv_value(quat[3]),
        "h30_quat_norm": _csv_value(pose.quat_norm),
        "h30_pose_status": _h30_pose_status(runtime),
        "h30_pose_score": f"{_h30_pose_score(runtime):.3f}",
        "h30_pose_reason": _h30_pose_reason(runtime),
        "h30_fusion_enabled": runtime.fusion_enabled,
        "h30_alert_enabled": runtime.alert_enabled,
        "base_risk_status": base_status,
        "base_risk_score": f"{_base_score(base_status):.3f}",
        "final_risk_status": final_status,
        "final_risk_score": f"{final_score:.3f}",
        "risk_sources": "+".join(risk_sources),
        "lidar_nearest_mm": _mm(summary.nearest_distance_m),
        "lidar_front_mm": _mm(summary.front_min_m),
        "lidar_left_mm": _mm(summary.left_min_m),
        "lidar_right_mm": _mm(summary.right_min_m),
        "lidar_back_mm": _mm(summary.rear_min_m),
        "yolo_detections_count": len(yolo.detections),
    }
    try:
        runtime.record_writer.writerow(row)
        runtime.samples_recorded += 1
    except Exception as exc:
        LOGGER.warning("H30 record write failed; continuing: %s", exc)


def _csv_value(value: Any) -> str:
    if value is None:
        return ""
    try:
        return f"{float(value):.6f}"
    except Exception:
        return str(value)


def _rc5_final_risk(base_status: str, h30: H30Runtime) -> tuple[str, float, list[str]]:
    return fuse_h30_with_base_status(base_status, h30.risk, h30.fusion_enabled)


def _base_score(status: str) -> float:
    if str(status).upper() == "DANGER":
        return 1.0
    if str(status).upper() == "WARNING":
        return 0.5
    return 0.0


def _h30_pose_status(h30: H30Runtime) -> str:
    return h30.risk.h30_pose_status if h30.risk is not None else "NOT_COMPUTED"


def _h30_pose_score(h30: H30Runtime) -> float:
    return h30.risk.h30_pose_score if h30.risk is not None else 0.0


def _h30_pose_reason(h30: H30Runtime) -> str:
    return h30.risk.h30_pose_reason if h30.risk is not None else "H30_SHADOW_RISK_OFF"


def _h30_value(value: float | None) -> str:
    if value is None:
        return "n/a"
    try:
        value = float(value)
    except Exception:
        return "n/a"
    if not np.isfinite(value):
        return "n/a"
    return f"{value:.2f}"


def _initialize_yolo(args: argparse.Namespace) -> YoloRuntime:
    requested = str(args.yolo_mode).lower()
    runtime = YoloRuntime(requested_mode=requested, active_mode="off", display_mode="OFF", device=str(args.yolo_device))
    if requested == "off":
        return runtime
    if requested == "mock":
        runtime.active_mode = "mock"
        runtime.display_mode = "MOCK"
        runtime.engine = OpenVINOYOLO(_yolo_config(args, None, "mock", []), mock=True)
        runtime.engine.load()
        return runtime

    model_path = _resolve_yolo_model(args.yolo_model)
    runtime.model_path = model_path
    if model_path is None:
        runtime.load_error = "No YOLO model found under models/ or configs/hardware.yaml"
        if requested == "auto":
            runtime.display_mode = "AUTO->OFF"
            LOGGER.warning("YOLO auto mode disabled: %s", runtime.load_error)
            return runtime
        return runtime

    labels, labels_source = _load_labels(model_path)
    runtime.labels_source = labels_source
    config = _yolo_config(args, model_path, "real", labels)
    try:
        engine = OpenVINOYOLO(config, mock=False)
        if labels:
            engine.classes = labels
        engine.load()
        _patch_yolo_input_layout(engine)
        runtime.engine = engine
        runtime.active_mode = "real"
        runtime.display_mode = "REAL"
        LOGGER.info("YOLO labels: %s", labels_source or "built-in/default")
        return runtime
    except Exception as exc:
        runtime.load_error = str(exc)
        if requested == "auto":
            runtime.active_mode = "off"
            runtime.display_mode = "AUTO->OFF"
            LOGGER.warning("YOLO auto mode fell back to OFF: %s", exc)
            return runtime
        return runtime


def _yolo_config(args: argparse.Namespace, model_path: Path | None, mode: str, labels: list[str]) -> dict[str, Any]:
    allowed_classes: list[str] = []
    if labels and any(label in DISPLAY_ALLOWED_CLASSES for label in labels):
        allowed_classes = sorted(DISPLAY_ALLOWED_CLASSES)
    return {
        "mode": mode,
        "model": "" if model_path is None else str(model_path),
        "device": str(args.yolo_device),
        "conf": float(args.yolo_conf),
        "iou_threshold": float(args.yolo_iou),
        "input_size": int(args.yolo_imgsz),
        "camera": "front_main",
        "allowed_classes": allowed_classes,
        "mock_classes": ["person", "bicycle", "motorcycle", "car"],
    }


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


def _resolve_yolo_model(model_arg: str) -> Path | None:
    if model_arg:
        path = Path(model_arg)
        if not path.is_absolute():
            path = ROOT / path
        return path if path.exists() else None

    candidates: list[Path] = []
    models_dir = ROOT / "models"
    patterns = ("*.xml", "**/*.xml", "*.onnx", "**/*.onnx")
    for pattern in patterns:
        candidates.extend(sorted(models_dir.glob(pattern)))

    try:
        config = load_config()
        yolo_cfg = config.get("yolo", {}) if isinstance(config.get("yolo", {}), dict) else {}
        config_model = str(yolo_cfg.get("model") or yolo_cfg.get("model_path") or "")
        if config_model:
            path = Path(config_model)
            candidates.append(path if path.is_absolute() else ROOT / path)
    except Exception as exc:
        LOGGER.debug("Ignoring config model lookup failure: %s", exc)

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
    search_dirs = [model_path.parent, ROOT / "models"]
    for directory in search_dirs:
        for name in ("coco.names", "labels.txt", "classes.txt"):
            path = directory / name
            if path.exists():
                labels = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
                if labels:
                    return labels, str(path)

    metadata = model_path.parent / "metadata.yaml"
    if metadata.exists():
        try:
            import yaml

            data = yaml.safe_load(metadata.read_text(encoding="utf-8")) or {}
            names = data.get("names")
            if isinstance(names, dict):
                labels = [str(names[key]) for key in sorted(names, key=lambda item: int(item))]
                return labels, str(metadata)
            if isinstance(names, list):
                labels = [str(item) for item in names]
                return labels, str(metadata)
        except Exception as exc:
            LOGGER.warning("Unable to read YOLO metadata labels from %s: %s", metadata, exc)

    return [str(idx) for idx in range(80)], "class_id fallback"


def _start_yolo_worker(runtime: YoloRuntime) -> None:
    if runtime.active_mode != "real" or runtime.engine is None or runtime.worker_thread is not None:
        return
    runtime.worker_thread = threading.Thread(target=_yolo_worker_loop, args=(runtime,), name="visionguard-yolo-worker", daemon=True)
    runtime.worker_thread.start()


def _stop_yolo_worker(runtime: YoloRuntime) -> None:
    runtime.stop_event.set()
    if runtime.worker_thread is not None:
        runtime.worker_thread.join(timeout=2.0)
        runtime.worker_thread = None


def _yolo_worker_loop(runtime: YoloRuntime) -> None:
    while not runtime.stop_event.is_set():
        with runtime.lock:
            frame = runtime.pending_frame
            runtime.pending_frame = None
        if frame is None:
            runtime.stop_event.wait(0.003)
            continue
        _run_yolo_inference(runtime, frame, time.monotonic())


def _update_yolo(runtime: YoloRuntime, frame: np.ndarray, args: argparse.Namespace, now_s: float) -> None:
    if runtime.active_mode not in {"mock", "real"} or runtime.engine is None:
        return
    runtime.frame_counter += 1
    every_n = max(1, int(args.yolo_every_n))
    if runtime.frame_counter > 1 and runtime.frame_counter % every_n != 0:
        return
    if runtime.active_mode == "real" and runtime.worker_thread is not None:
        with runtime.lock:
            runtime.pending_frame = frame.copy()
        return
    _run_yolo_inference(runtime, frame, now_s)


def _run_yolo_inference(runtime: YoloRuntime, frame: np.ndarray, now_s: float) -> None:
    try:
        t0 = time.perf_counter()
        detections = runtime.engine.infer(frame) if runtime.engine is not None else []
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        engine_fps = getattr(runtime.engine, "last_fps", None) if runtime.engine is not None else None
        with runtime.lock:
            runtime.last_inference_ms = elapsed_ms
            runtime.model_fps = float(engine_fps) if engine_fps else (1000.0 / elapsed_ms if elapsed_ms > 0 else 0.0)
            runtime.detections = sorted(detections, key=lambda det: det.confidence, reverse=True)[:MAX_DETECTIONS]
            runtime.inferences_total += 1
            runtime.inferences_window += 1
    except Exception as exc:
        if now_s - runtime.last_warning_s >= 1.0:
            LOGGER.warning("YOLO inference failed; keeping previous detections: %s", exc)
            runtime.last_warning_s = now_s


def _lidar_status(summary: LidarSectorSummary, warn_mm: float, danger_mm: float) -> str:
    nearest_mm = None if summary.nearest_distance_m is None else summary.nearest_distance_m * 1000.0
    if nearest_mm is None:
        return "UNKNOWN"
    if nearest_mm <= float(danger_mm):
        return "DANGER"
    if nearest_mm <= float(warn_mm):
        return "WARNING"
    return "SAFE"


def _fused_status(summary: LidarSectorSummary, detections: list[Detection], warn_mm: float, danger_mm: float) -> tuple[str, str]:
    lidar_status = _lidar_status(summary, warn_mm, danger_mm)
    object_detected = _object_detected(detections)
    if lidar_status == "DANGER":
        return "DANGER", "LiDAR DANGER" + (" + OBJECT" if object_detected else "")
    if lidar_status == "WARNING":
        return "WARNING", "LiDAR WARNING" + (" + OBJECT" if object_detected else "")
    if lidar_status == "SAFE" and object_detected:
        return "SAFE", "OBJECT DETECTED"
    if lidar_status == "UNKNOWN" and object_detected:
        return "WARNING", "LiDAR UNKNOWN + OBJECT"
    if lidar_status == "UNKNOWN":
        return "UNKNOWN", "LiDAR WAITING"
    return "SAFE", "CLEAR"


def _object_detected(detections: list[Detection]) -> bool:
    return any(det.class_name in OBJECT_CLASSES for det in detections)


def _render_hud(
    base_hud: Any,
    cameras: list[Any],
    lidar_runtime: Any,
    history: deque[tuple[float, LidarPoint]],
    summary: LidarSectorSummary,
    status: str,
    status_note: str,
    yolo: YoloRuntime,
    h30: H30Runtime,
    args: argparse.Namespace,
) -> np.ndarray:
    canvas = np.zeros((CANVAS_H, CANVAS_W, 3), dtype=np.uint8)
    canvas[:] = (12, 14, 18)

    _draw_status_bar(canvas, status)
    front, cover_meta = _front_panel(cameras[0], CANVAS_W, FRONT_H)
    _draw_detections(front, yolo.detections, cover_meta)
    canvas[STATUS_H:STATUS_H + FRONT_H, 0:CANVAS_W] = front
    _front_labels(canvas, cameras[0], yolo)
    _draw_h30_overlay(canvas, h30)

    left = base_hud._camera_panel(cameras[1], REAR_W, REAR_H, cover=False)
    right = base_hud._camera_panel(cameras[2], REAR_W, REAR_H, cover=False)
    canvas[REAR_Y:REAR_Y + REAR_H, LEFT_X:LEFT_X + REAR_W] = left
    canvas[REAR_Y:REAR_Y + REAR_H, RIGHT_X:RIGHT_X + REAR_W] = right
    _panel_border(canvas, LEFT_X, REAR_Y, REAR_W, REAR_H, (70, 80, 88), 1)
    _panel_border(canvas, RIGHT_X, REAR_Y, REAR_W, REAR_H, (70, 80, 88), 1)
    _panel_label(canvas, f"REAR_LEFT {cameras[1].device}", (LEFT_X + 12, REAR_Y + 28), width=310)
    _panel_label(canvas, f"REAR_RIGHT {cameras[2].device}", (RIGHT_X + 12, REAR_Y + 28), width=320)

    points = [point for _, point in history]
    radar = _render_radar(points, summary, status, args, lidar_runtime)
    canvas[RADAR_Y:RADAR_Y + RADAR_SIZE, RADAR_X:RADAR_X + RADAR_SIZE] = radar
    if args.show_lidar_debug:
        _draw_lidar_debug(canvas, _lidar_debug(points, summary, lidar_runtime, args))
    _draw_info_bar(canvas, cameras, lidar_runtime, summary, status, status_note, yolo, h30, args)
    _draw_risk_border(canvas, status)
    return canvas


def _draw_status_bar(canvas: np.ndarray, status: str) -> None:
    color = STATUS_COLORS.get(status, STATUS_COLORS["UNKNOWN"])
    cv2.rectangle(canvas, (0, 0), (CANVAS_W - 1, STATUS_H - 1), (24, 28, 34), -1)
    cv2.line(canvas, (0, STATUS_H - 1), (CANVAS_W - 1, STATUS_H - 1), (62, 70, 78), 1, cv2.LINE_AA)
    cv2.putText(canvas, "VisionGuard HUD", (28, 52), cv2.FONT_HERSHEY_SIMPLEX, 1.12, (240, 245, 250), 2, cv2.LINE_AA)
    cv2.putText(canvas, "THREE-CAM + LiDAR + YOLO", (410, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.90, (210, 225, 235), 2, cv2.LINE_AA)
    cv2.rectangle(canvas, (1080, 16), (1252, 64), color, 2, cv2.LINE_AA)
    text_size, _ = cv2.getTextSize(status, cv2.FONT_HERSHEY_SIMPLEX, 0.82, 2)
    text_x = 1080 + (172 - text_size[0]) // 2
    cv2.putText(canvas, status, (text_x, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.82, color, 2, cv2.LINE_AA)


def _front_panel(cam: Any, width: int, height: int) -> tuple[np.ndarray, CoverMeta | None]:
    if cam.last_frame is None:
        return _camera_lost_panel(cam, width, height), None
    frame = cam.last_frame
    src_h, src_w = frame.shape[:2]
    scale = max(width / max(1, src_w), height / max(1, src_h))
    new_w = max(1, int(round(src_w * scale)))
    new_h = max(1, int(round(src_h * scale)))
    resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)
    crop_x = max(0, (new_w - width) // 2)
    crop_y = max(0, (new_h - height) // 2)
    panel = resized[crop_y:crop_y + height, crop_x:crop_x + width].copy()
    return panel, CoverMeta(src_w, src_h, scale, crop_x, crop_y, width, height)


def _draw_detections(panel: np.ndarray, detections: list[Detection], meta: CoverMeta | None) -> None:
    if meta is None:
        return
    for det in detections[:MAX_DETECTIONS]:
        x1 = int(round(det.x1 * meta.scale - meta.crop_x))
        y1 = int(round(det.y1 * meta.scale - meta.crop_y))
        x2 = int(round(det.x2 * meta.scale - meta.crop_x))
        y2 = int(round(det.y2 * meta.scale - meta.crop_y))
        x1 = int(np.clip(x1, 0, meta.panel_w - 1))
        x2 = int(np.clip(x2, 0, meta.panel_w - 1))
        y1 = int(np.clip(y1, 0, meta.panel_h - 1))
        y2 = int(np.clip(y2, 0, meta.panel_h - 1))
        if x2 <= x1 or y2 <= y1:
            continue
        color = (80, 230, 220) if det.class_name in OBJECT_CLASSES else (80, 220, 120)
        cv2.rectangle(panel, (x1, y1), (x2, y2), color, 2, cv2.LINE_AA)
        label = f"{det.class_name} {det.confidence:.2f}"
        text_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
        tx = x1
        ty = max(18, y1 - 6)
        cv2.rectangle(panel, (tx, ty - text_size[1] - 6), (tx + text_size[0] + 8, ty + 4), (0, 0, 0), -1)
        cv2.putText(panel, label, (tx + 4, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.48, color, 1, cv2.LINE_AA)


def _front_labels(canvas: np.ndarray, cam: Any, yolo: YoloRuntime) -> None:
    _panel_label(canvas, f"FRONT_MAIN {cam.device}", (18, STATUS_H + 34), width=360)
    _panel_label(canvas, f"YOLO: {yolo.display_mode}", (18, STATUS_H + 70), color=(170, 230, 255), width=260)
    _panel_label(canvas, f"device: {yolo.device}", (18, STATUS_H + 106), color=(210, 225, 235), width=230)
    yolo_line = f"yolo_fps={yolo.fps:.1f} det={len(yolo.detections)}"
    _panel_label(canvas, yolo_line, (18, STATUS_H + 142), color=(210, 225, 235), width=280)


def _lidar_debug(points: list[LidarPoint], summary: LidarSectorSummary, lidar_runtime: Any, args: argparse.Namespace) -> dict[str, Any]:
    closest_point = _closest_lidar_point(points)
    closest_angle = summary.nearest_angle_deg
    if closest_angle is None and closest_point is not None:
        closest_angle = closest_point.angle_deg
    closest_sector = summary.nearest_zone or _sector_from_angle(closest_angle)
    danger_mm = float(args.danger_mm) if hasattr(args, "danger_mm") else None
    warn_mm = float(args.warn_mm) if hasattr(args, "warn_mm") else None
    red_point_count = 0
    near_point_count = 0
    for point in points:
        if not point.valid or point.distance_m <= 0.0:
            continue
        distance_mm = point.distance_m * 1000.0
        if danger_mm is not None and distance_mm <= danger_mm:
            red_point_count += 1
        if warn_mm is not None and distance_mm <= warn_mm:
            near_point_count += 1
    return {
        "lidar_packets": int(getattr(lidar_runtime.lidar, "packets_received", 0)),
        "lidar_points": int(getattr(lidar_runtime.lidar, "points_received", 0)),
        "nearest_mm": _mm(summary.nearest_distance_m),
        "front_mm": _mm(summary.front_min_m),
        "left_mm": _mm(summary.left_min_m),
        "right_mm": _mm(summary.right_min_m),
        "back_mm": _mm(summary.rear_min_m),
        "closest_angle_deg": "n/a" if closest_angle is None else f"{float(closest_angle):.1f}",
        "closest_sector": closest_sector or "n/a",
        "danger_threshold_mm": "n/a" if danger_mm is None else str(int(round(danger_mm))),
        "warning_threshold_mm": "n/a" if warn_mm is None else str(int(round(warn_mm))),
        "near_point_count": near_point_count,
        "red_point_count": red_point_count,
    }


def _closest_lidar_point(points: list[LidarPoint]) -> LidarPoint | None:
    valid_points = [point for point in points if point.valid and point.distance_m > 0.0]
    if not valid_points:
        return None
    return min(valid_points, key=lambda point: point.distance_m)


def _sector_from_angle(angle_deg: float | None) -> str | None:
    if angle_deg is None:
        return None
    angle = float(angle_deg) % 360.0
    if angle >= 315.0 or angle < 45.0:
        return "front"
    if 45.0 <= angle < 135.0:
        return "left"
    if 135.0 <= angle < 225.0:
        return "back"
    return "right"


def _draw_lidar_debug(canvas: np.ndarray, debug: dict[str, Any]) -> None:
    x, y, w, h = RADAR_X + 8, RADAR_Y + 54, RADAR_SIZE - 16, 132
    cv2.rectangle(canvas, (x, y), (x + w, y + h), (0, 0, 0), -1)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), (120, 150, 170), 1, cv2.LINE_AA)
    lines = [
        "LiDAR DEBUG",
        f"pkt={debug['lidar_packets']} pts={debug['lidar_points']}",
        f"near={debug['nearest_mm']} F={debug['front_mm']} L={debug['left_mm']}",
        f"R={debug['right_mm']} B={debug['back_mm']}",
        f"angle={debug['closest_angle_deg']} sector={debug['closest_sector']}",
        f"warn={debug['warning_threshold_mm']} danger={debug['danger_threshold_mm']} near={debug['near_point_count']} red={debug['red_point_count']}",
    ]
    yy = y + 20
    for idx, line in enumerate(lines):
        color = (190, 225, 245) if idx == 0 else (225, 232, 238)
        scale = 0.42 if idx == 0 else 0.34
        thick = 1
        cv2.putText(canvas, line[:50], (x + 8, yy), cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick, cv2.LINE_AA)
        yy += 21


def _draw_h30_overlay(canvas: np.ndarray, h30: H30Runtime) -> None:
    if not h30.enabled:
        return
    x, y, w, h = 900, STATUS_H + 24, 350, 112
    color = _h30_color(h30)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), (0, 0, 0), -1)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), color, 1, cv2.LINE_AA)
    cv2.putText(canvas, h30.status, (x + 12, y + 27), cv2.FONT_HERSHEY_SIMPLEX, 0.58, color, 2, cv2.LINE_AA)
    pose = h30.pose
    cv2.putText(
        canvas,
        f"pitch={_h30_value(pose.pitch_deg if pose else None)} roll={_h30_value(pose.roll_deg if pose else None)} yaw={_h30_value(pose.yaw_deg if pose else None)}",
        (x + 12, y + 55),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (230, 238, 245),
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        canvas,
        f"valid={h30.valid_rate * 100.0:.1f}% accel={_h30_value(pose.accel_norm if pose else None)} quat={_h30_value(pose.quat_norm if pose else None)}",
        (x + 12, y + 78),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.42,
        (205, 218, 230),
        1,
        cv2.LINE_AA,
    )
    mode = f"DISPLAY ONLY | FUSION {'ON' if h30.fusion_enabled else 'OFF'} | ALERT {'ON' if h30.alert_enabled else 'OFF'}"
    cv2.putText(canvas, mode, (x + 12, y + 101), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (170, 230, 255), 1, cv2.LINE_AA)


def _h30_info_line(h30: H30Runtime) -> str:
    if not h30.enabled:
        return ""
    pose = h30.pose
    return (
        f"{h30.status} pitch={_h30_value(pose.pitch_deg if pose else None)} "
        f"roll={_h30_value(pose.roll_deg if pose else None)} yaw={_h30_value(pose.yaw_deg if pose else None)} "
        f"pose={_h30_pose_status(h30)} score={_h30_pose_score(h30):.2f} DISPLAY_ONLY FUSION_{'ON' if h30.fusion_enabled else 'OFF'} ALERT_{'ON' if h30.alert_enabled else 'OFF'}"
    )


def _h30_color(h30: H30Runtime) -> tuple[int, int, int]:
    if not h30.enabled:
        return (150, 160, 170)
    if h30.status == "H30 OK":
        return (80, 230, 180)
    if h30.status == "H30 INVALID":
        return STATUS_COLORS["WARNING"]
    return STATUS_COLORS["UNKNOWN"]


def _draw_info_bar(
    canvas: np.ndarray,
    cameras: list[Any],
    lidar_runtime: Any,
    summary: LidarSectorSummary,
    status: str,
    status_note: str,
    yolo: YoloRuntime,
    h30: H30Runtime,
    args: argparse.Namespace,
) -> None:
    cv2.rectangle(canvas, (0, INFO_Y), (CANVAS_W - 1, CANVAS_H - 1), (20, 23, 28), -1)
    color = STATUS_COLORS.get(status, STATUS_COLORS["UNKNOWN"])
    line1 = (
        f"{status_note}  nearest={_mm(summary.nearest_distance_m)}  front={_mm(summary.front_min_m)}  "
        f"left={_mm(summary.left_min_m)}  right={_mm(summary.right_min_m)}  back={_mm(summary.rear_min_m)}"
    )
    line2 = (
        f"front_fps={cameras[0].fps:.1f}  left_fps={cameras[1].fps:.1f}  right_fps={cameras[2].fps:.1f}  "
        f"yolo_fps={yolo.fps:.1f}  yolo_detections={len(yolo.detections)}  yolo={yolo.display_mode}/{yolo.device}"
    )
    line3 = (
        f"lidar_packets={lidar_runtime.packets_window}/s total={lidar_runtime.lidar.packets_received}  "
        f"lidar_points={lidar_runtime.points_window}/s total={lidar_runtime.lidar.points_received}  "
        f"min/warn/danger={int(args.min_distance_mm)}/{int(args.warn_mm)}/{int(args.danger_mm)}mm"
    )
    line4 = _h30_info_line(h30)
    cv2.putText(canvas, status, (20, INFO_Y + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.60, color, 2, cv2.LINE_AA)
    cv2.putText(canvas, line1, (140, INFO_Y + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (232, 238, 242), 1, cv2.LINE_AA)
    cv2.putText(canvas, line2, (20, INFO_Y + 43), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (205, 215, 224), 1, cv2.LINE_AA)
    cv2.putText(canvas, line3, (20, INFO_Y + 64), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (190, 205, 215), 1, cv2.LINE_AA)
    if line4:
        cv2.putText(canvas, line4, (735, INFO_Y + 64), cv2.FONT_HERSHEY_SIMPLEX, 0.45, _h30_color(h30), 1, cv2.LINE_AA)


def _render_radar(
    points: Iterable[LidarPoint],
    summary: LidarSectorSummary,
    status: str,
    args: argparse.Namespace,
    lidar_runtime: Any,
) -> np.ndarray:
    radar = np.zeros((RADAR_SIZE, RADAR_SIZE, 3), dtype=np.uint8)
    radar[:] = (4, 7, 10)
    center = RADAR_SIZE // 2
    px_per_m = (RADAR_SIZE * 0.43) / MAX_RADAR_M
    grid_color = (72, 82, 90)
    label_color = (168, 182, 194)

    for meters in (1, 2, 3):
        radius = int(round(meters * px_per_m))
        cv2.circle(radar, (center, center), radius, grid_color, 1, cv2.LINE_AA)
        cv2.putText(radar, f"{meters}m", (center + radius + 3, center - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.34, (128, 142, 154), 1, cv2.LINE_AA)

    for angle, label, label_offset in ((0.0, "FRONT", (-28, 15)), (90.0, "LEFT", (10, 5)), (180.0, "BACK", (-25, -8)), (270.0, "RIGHT", (-55, 5))):
        x, y = _project_radar(angle, MAX_RADAR_M, center, px_per_m)
        cv2.line(radar, (center, center), (x, y), (82, 95, 104), 1, cv2.LINE_AA)
        lx, ly = _project_radar(angle, MAX_RADAR_M * 1.05, center, px_per_m)
        cv2.putText(radar, label, (lx + label_offset[0], ly + label_offset[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.38, label_color, 1, cv2.LINE_AA)

    for point in points:
        if not point.valid or point.distance_m <= 0.0 or point.distance_m > MAX_RADAR_M:
            continue
        distance_mm = point.distance_m * 1000.0
        color = STATUS_COLORS["SAFE"]
        if distance_mm <= float(args.danger_mm):
            color = STATUS_COLORS["DANGER"]
        elif distance_mm <= float(args.warn_mm):
            color = STATUS_COLORS["WARNING"]
        cv2.circle(radar, _project_radar(point.angle_deg, point.distance_m, center, px_per_m), 2, color, -1, cv2.LINE_AA)

    cv2.circle(radar, (center, center), 6, (235, 240, 245), -1, cv2.LINE_AA)
    cv2.arrowedLine(radar, (center, center), _project_radar(0.0, 0.34, center, px_per_m), (235, 240, 245), 2, cv2.LINE_AA, tipLength=0.35)
    cv2.putText(radar, "LiDAR RADAR", (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (238, 242, 245), 2, cv2.LINE_AA)
    cv2.putText(radar, f"offset {args.angle_offset_deg:.1f} deg", (12, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (155, 168, 178), 1, cv2.LINE_AA)
    if summary.nearest_distance_m is None:
        cv2.putText(radar, "LiDAR WAITING", (66, 158), cv2.FONT_HERSHEY_SIMPLEX, 0.58, STATUS_COLORS["UNKNOWN"], 2, cv2.LINE_AA)
    else:
        cv2.putText(radar, f"{_mm(summary.nearest_distance_m)} mm", (96, 282), cv2.FONT_HERSHEY_SIMPLEX, 0.58, STATUS_COLORS.get(status, STATUS_COLORS["UNKNOWN"]), 2, cv2.LINE_AA)
    cv2.putText(radar, f"pkt {lidar_runtime.lidar.packets_received}", (12, 282), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (160, 174, 184), 1, cv2.LINE_AA)
    _panel_border(radar, 0, 0, RADAR_SIZE, RADAR_SIZE, STATUS_COLORS.get(status, STATUS_COLORS["UNKNOWN"]), 2)
    return radar


def _project_radar(angle_deg: float, distance_m: float, center: int, px_per_m: float) -> tuple[int, int]:
    distance = min(MAX_RADAR_M, max(0.0, float(distance_m)))
    angle = np.deg2rad(float(angle_deg) % 360.0)
    x = center - int(round(np.sin(angle) * distance * px_per_m))
    y = center - int(round(np.cos(angle) * distance * px_per_m))
    return x, y


def _camera_lost_panel(cam: Any, width: int, height: int) -> np.ndarray:
    panel = np.zeros((height, width, 3), dtype=np.uint8)
    panel[:] = (18, 20, 24)
    cv2.rectangle(panel, (0, 0), (width - 1, height - 1), (55, 62, 70), 1, cv2.LINE_AA)
    text = "CAMERA LOST"
    text_size, _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 1.0, 2)
    x = max(12, (width - text_size[0]) // 2)
    y = max(40, height // 2)
    cv2.putText(panel, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (70, 80, 235), 2, cv2.LINE_AA)
    cv2.putText(panel, f"{cam.label} {cam.device}", (18, min(height - 18, y + 34)), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (170, 180, 190), 1, cv2.LINE_AA)
    return panel


def _panel_label(canvas: np.ndarray, text: str, origin: tuple[int, int], *, color: tuple[int, int, int] = (242, 246, 250), width: int = 390) -> None:
    x, y = origin
    cv2.rectangle(canvas, (x - 7, y - 24), (x + width, y + 8), (0, 0, 0), -1)
    cv2.putText(canvas, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.62, color, 2, cv2.LINE_AA)


def _panel_border(canvas: np.ndarray, x: int, y: int, width: int, height: int, color: tuple[int, int, int], thickness: int) -> None:
    cv2.rectangle(canvas, (x, y), (x + width - 1, y + height - 1), color, thickness, cv2.LINE_AA)


def _draw_risk_border(canvas: np.ndarray, status: str) -> None:
    color = STATUS_COLORS.get(status, STATUS_COLORS["UNKNOWN"])
    thickness = 5 if status in {"DANGER", "WARNING"} else 3
    _panel_border(canvas, 2, 2, CANVAS_W - 4, CANVAS_H - 4, color, thickness)


def _mm(value_m: float | None) -> str:
    return "n/a" if value_m is None else str(int(round(value_m * 1000.0)))


if __name__ == "__main__":
    raise SystemExit(main())
