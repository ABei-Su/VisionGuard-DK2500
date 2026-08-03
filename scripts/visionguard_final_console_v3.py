#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import logging
import os
import sys
import time
from collections import deque
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cv2
import numpy as np

from visionguard.fusion.lidar_sector_filter import LidarSectorFilter, LidarSectorFilterConfig
from visionguard.fusion.risk_fusion_final import FinalRiskState, RiskFusionFinal
from visionguard.fusion.ttc_estimator import TTCEstimator, TTCState
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.lidar.types import LidarPoint, LidarSectorSummary
from visionguard.perception.detection_tracker import DetectionTracker
from visionguard.perception.detection_types import FilteredDetections, TrackedDetection
from visionguard.perception.domain_filter import make_domain_filter
from visionguard.perception.model_registry import ModelInfo, resolve_model
from visionguard.perception.safety_classes import load_safety_class_config
from visionguard.ui.final_theme import CLASS_COLOR, FINAL_COLORS as COLORS, STATUS_COLOR
from visionguard.ui.final_widgets import fill_panel, panel_border, put_text, wrap_text

LOGGER = logging.getLogger("visionguard_final_console_v3")

FOURCC = "MJPG"
DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
DEFAULT_FPS = 30
WINDOW_NAME = "VisionGuard Final Console V3"
POINT_HISTORY_S = 0.65
MAX_DETECTIONS_PER_CAMERA = 20
CAMERA_ORDER = ("front", "left", "right")
CAMERA_LABELS = {"front": "FRONT_MAIN", "left": "REAR_LEFT", "right": "REAR_RIGHT"}
CAMERA_ROLES = {
    "front": "forward hazard",
    "left": "left blind-zone hazard",
    "right": "right blind-zone hazard",
}


def main() -> int:
    base = _load_script_module("visionguard_operator_console_base", ROOT / "scripts" / "visionguard_operator_console.py")
    v2 = _load_script_module("visionguard_operator_console_v2_base", ROOT / "scripts" / "visionguard_operator_console_v2.py")
    v2.BASE = base
    parser = _build_parser()
    args = parser.parse_args()
    base._setup_logging()

    show_window = not args.headless
    if show_window and not base._has_display():
        LOGGER.warning("No DISPLAY/WAYLAND_DISPLAY detected. Falling back to headless mode.")
        show_window = False

    openvino_devices = _openvino_devices()
    selected_device, npu_status = _select_openvino_device(args.yolo_device, args.prefer_npu, openvino_devices)
    yolo_args = argparse.Namespace(**vars(args))
    yolo_args.yolo_device = selected_device
    model_info = resolve_model(args.yolo_model, root=ROOT)
    safety_config = load_safety_class_config(ROOT / "configs" / "safety_classes.yaml")
    class_filter = make_domain_filter(
        safety_config,
        profile=args.class_profile,
        yolo_conf=args.yolo_conf,
        safe_classes=args.safe_classes,
        medium_classes=args.medium_classes,
        blocked_classes=args.blocked_classes,
    )
    enabled_cameras = base._parse_yolo_cameras(args.yolo_cameras)
    yolo = base._initialize_yolo(yolo_args, enabled_cameras)
    yolo.final_npu_status = npu_status
    yolo.final_model_info = model_info
    if args.yolo_mode == "real" and yolo.active_mode != "real":
        LOGGER.error("YOLO real mode failed: %s", yolo.load_error or "model unavailable")
        return 1

    cameras = {
        "front": base.CameraRuntime("front", "FRONT_MAIN", args.front),
        "left": base.CameraRuntime("left", "REAR_LEFT", args.left),
        "right": base.CameraRuntime("right", "REAR_RIGHT", args.right),
    }
    lidar_runtime = base.LidarRuntime(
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
    lidar_filter = LidarSectorFilter(
        LidarSectorFilterConfig(
            percentile=args.lidar_percentile,
            smoothing_alpha=args.distance_smoothing,
            min_distance_mm=args.min_distance_mm,
            max_history=8,
        )
    )
    ttc_estimator = TTCEstimator(history_sec=3.0, min_points=3, min_speed_mm_s=50.0)
    risk_fusion = RiskFusionFinal(
        high_risk_classes=class_filter.high_risk,
        medium_risk_classes=class_filter.medium_risk,
        warn_mm=args.warn_mm,
        danger_mm=args.danger_mm,
        critical_mm=args.critical_mm,
        ttc_warning_sec=args.ttc_warning_sec,
        ttc_danger_sec=args.ttc_danger_sec,
        sector_filter=args.sector_filter,
    )
    recorder = v2.DemoRecorder(args)
    base._start_yolo_worker(yolo)

    point_history: deque[tuple[float, LidarPoint]] = deque(maxlen=24000)
    summary = base._empty_summary(args.angle_offset_deg)
    lidar_state = lidar_filter.update(summary, [])
    ttc_info: dict[str, TTCState] = {}
    filter_results: dict[str, FilteredDetections] = {key: FilteredDetections() for key in CAMERA_ORDER}
    tracks: dict[str, list[TrackedDetection]] = {key: [] for key in CAMERA_ORDER}
    stable_tracks: dict[str, list[TrackedDetection]] = {key: [] for key in CAMERA_ORDER}
    risk = FinalRiskState()
    last_canvas: np.ndarray | None = None
    yolo.last_scheduled_camera = "none"

    LOGGER.info(
        "VisionGuard Final Console V3 start: front=%s left=%s right=%s lidar=%s baud=%d camera=%dx%d@%d %s canvas=%dx%d scale=%.2f headless=%s yolo=%s requested_device=%s selected_device=%s npu_status=%s model=%s model_truth=%s",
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
        args.yolo_device,
        selected_device,
        npu_status,
        yolo.model_path or "none",
        model_info.description,
    )

    start_s = time.monotonic()
    last_report_s = start_s
    last_packets_total = 0
    last_points_total = 0

    try:
        now_s = time.monotonic()
        for cam in cameras.values():
            base._try_open_camera(cam, args.width, args.height, args.fps, now_s)
        base._try_open_lidar(lidar_runtime, now_s)

        while True:
            now_s = time.monotonic()
            elapsed_s = now_s - start_s
            if args.seconds > 0 and elapsed_s >= args.seconds:
                break

            for cam in cameras.values():
                base._read_camera(cam, args.width, args.height, args.fps, now_s)

            v2._schedule_yolo_v2(yolo, cameras, yolo_args, now_s)
            base._read_lidar(lidar_runtime, point_history, args.min_distance_mm, now_s)
            _prune_points(point_history, now_s)
            summary = base._summarize_points(lidar_runtime.lidar, point_history, args.angle_offset_deg)
            raw_detections = base._visible_detections_by_camera(yolo, now_s, args.detection_ttl_sec)
            filter_results, tracks, stable_tracks = v2._filter_and_track(
                raw_detections,
                cameras,
                trackers,
                class_filter,
                args,
                now_s,
            )
            lidar_state = lidar_filter.update(summary, [point for _, point in point_history])
            ttc_info = ttc_estimator.update(lidar_state.sector_map, now_s) if args.ttc_enable else {}
            risk = risk_fusion.update(
                lidar=lidar_state,
                ttc_by_sector=ttc_info,
                stable_tracks=stable_tracks,
                all_tracks=tracks,
                filter_results=filter_results,
                now_s=now_s,
            )

            need_canvas = show_window or recorder.enabled or args.save_screenshot
            if need_canvas:
                last_canvas = render_final_console(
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
                    model_info,
                    args,
                    elapsed_s,
                    openvino_devices,
                )
                recorder.write(last_canvas, elapsed_s)
                if show_window:
                    cv2.imshow(WINDOW_NAME, base._scale_for_display(last_canvas, args.display_scale))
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
                _log_status(cameras, lidar_runtime, lidar_state, filter_results, tracks, stable_tracks, risk, yolo, model_info)
                last_report_s = now_s

    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    finally:
        elapsed_s = max(1e-6, time.monotonic() - start_s)
        recorder.release()
        if args.save_screenshot:
            if last_canvas is None:
                last_canvas = render_final_console(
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
                    model_info,
                    args,
                    elapsed_s,
                    openvino_devices,
                )
            _save_screenshot(last_canvas, args.screenshot_path)
        base._stop_yolo_worker(yolo)
        for cam in cameras.values():
            base._release_camera(cam)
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
        "VisionGuard Final Console V3 stopped: elapsed=%.1fs status=%s score=%d reason=%s action=%s avg_front_fps=%.1f avg_left_fps=%.1f avg_right_fps=%.1f yolo_fps=%.1f lidar_packets=%d lidar_points=%d npu_status=%s model=%s training_status=NOT_YET blocked=%s record_frames=%d record_path=%s",
        elapsed_s,
        risk.status,
        risk.score,
        risk.reason,
        risk.action,
        cameras["front"].frames_total / elapsed_s,
        cameras["left"].frames_total / elapsed_s,
        cameras["right"].frames_total / elapsed_s,
        yolo.fps,
        lidar_runtime.lidar.packets_received,
        lidar_runtime.lidar.points_received,
        npu_status,
        model_info.description,
        _blocked_summary(filter_results),
        recorder.frames,
        recorder.path if recorder.enabled else "none",
    )
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VisionGuard Final Console V3: final engineering demo with NPU diagnostics, dataset pipeline, and final risk fusion.")
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default="/dev/ttyUSB0")
    parser.add_argument("--lidar-baud", "--baud", dest="lidar_baud", type=int, default=230400)
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS)
    parser.add_argument("--canvas-width", type=int, default=1920)
    parser.add_argument("--canvas-height", type=int, default=1080)
    parser.add_argument("--display-scale", type=float, default=0.65)
    parser.add_argument("--ui-mode", choices=("demo", "operator", "debug"), default="demo")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--seconds", type=float, default=0.0)

    parser.add_argument("--min-distance-mm", type=float, default=250.0)
    parser.add_argument("--warn-mm", type=float, default=1000.0)
    parser.add_argument("--danger-mm", type=float, default=500.0)
    parser.add_argument("--critical-mm", type=float, default=350.0)
    parser.add_argument("--angle-offset-deg", type=float, default=0.0)
    parser.add_argument("--lidar-percentile", type=float, default=12.0)

    parser.add_argument("--yolo-mode", choices=("off", "mock", "real", "auto"), default="auto")
    parser.add_argument("--yolo-device", choices=("CPU", "GPU", "NPU", "AUTO"), default="CPU")
    parser.add_argument("--prefer-npu", action="store_true")
    parser.add_argument("--yolo-model", default="")
    parser.add_argument("--yolo-conf", type=float, default=0.35)
    parser.add_argument("--yolo-iou", type=float, default=0.45)
    parser.add_argument("--yolo-imgsz", type=int, default=640)
    parser.add_argument("--yolo-cameras", default="front")
    parser.add_argument("--front-yolo-every-n", type=int, default=3)
    parser.add_argument("--rear-yolo-every-n", type=int, default=8)
    parser.add_argument("--max-yolo-fps", type=float, default=12.0)
    parser.add_argument("--detection-ttl-sec", type=float, default=1.2)

    parser.add_argument("--safe-classes", default="")
    parser.add_argument("--medium-classes", default="")
    parser.add_argument("--blocked-classes", default="")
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
    parser.add_argument("--record-path", default="data/demo_recordings/visionguard_final_v3.mp4")
    parser.add_argument("--record-fps", type=float, default=20.0)
    parser.add_argument("--record-scale", type=float, default=1.0)
    parser.add_argument("--save-screenshot", action="store_true")
    parser.add_argument("--screenshot-path", default="data/demo_recordings/visionguard_final_v3.jpg")
    parser.add_argument("--record-max-seconds", type=float, default=0.0)
    return parser


def render_final_console(
    cameras: dict[str, Any],
    lidar_runtime: Any,
    point_history: deque[tuple[float, LidarPoint]],
    summary: LidarSectorSummary,
    lidar_state: Any,
    ttc_info: dict[str, TTCState],
    filter_results: dict[str, FilteredDetections],
    tracks: dict[str, list[TrackedDetection]],
    stable_tracks: dict[str, list[TrackedDetection]],
    risk: FinalRiskState,
    yolo: Any,
    recorder: Any,
    model_info: ModelInfo,
    args: argparse.Namespace,
    elapsed_s: float,
    openvino_devices: list[str],
) -> np.ndarray:
    v2 = sys.modules["visionguard_operator_console_v2_base"]
    width = int(args.canvas_width)
    height = int(args.canvas_height)
    canvas = np.zeros((height, width, 3), dtype=np.uint8)
    canvas[:] = COLORS["bg"]
    color = STATUS_COLOR.get(risk.status, COLORS["unknown"])

    _draw_header(canvas, risk, yolo, model_info, args, openvino_devices)
    _draw_camera_card(canvas, cameras["front"], filter_results["front"], tracks["front"], stable_tracks["front"], (24, 122, 1110, 650), yolo, main=True, v2=v2)
    _draw_camera_card(canvas, cameras["left"], filter_results["left"], tracks["left"], stable_tracks["left"], (24, 802, 540, 248), yolo, main=False, v2=v2)
    _draw_camera_card(canvas, cameras["right"], filter_results["right"], tracks["right"], stable_tracks["right"], (588, 802, 546, 248), yolo, main=False, v2=v2)
    _draw_situation(canvas, (1160, 122, 736, 650), point_history, summary, lidar_state, ttc_info, risk, args, lidar_runtime, v2)
    _draw_system(canvas, (1160, 802, 736, 248), cameras, lidar_runtime, filter_results, tracks, stable_tracks, ttc_info, risk, yolo, recorder, model_info, args, elapsed_s, openvino_devices)
    panel_border(canvas, (2, 2, width - 4, height - 4), color, 4 if risk.status in {"DANGER", "WARNING"} else 2)
    put_text(canvas, "q / Q / Esc exit", (width - 210, height - 18), scale=0.48, color=COLORS["muted"])
    if recorder.active:
        cv2.circle(canvas, (34, height - 24), 8, COLORS["red"], -1, cv2.LINE_AA)
        put_text(canvas, f"REC {recorder.frames} {recorder.path}", (52, height - 18), scale=0.44, color=COLORS["text"])
    return canvas


def _draw_header(canvas: np.ndarray, risk: FinalRiskState, yolo: Any, model_info: ModelInfo, args: argparse.Namespace, openvino_devices: list[str]) -> None:
    width = canvas.shape[1]
    color = STATUS_COLOR.get(risk.status, COLORS["unknown"])
    cv2.rectangle(canvas, (0, 0), (width - 1, 96), COLORS["panel"], -1)
    cv2.line(canvas, (0, 95), (width - 1, 95), color, 3, cv2.LINE_AA)
    put_text(canvas, "VisionGuard Final Console V3", (28, 38), scale=1.0, color=COLORS["text"], thickness=2)
    put_text(canvas, "Four-Hardware Loop | Dataset Pipeline | Algorithm Final V3", (30, 70), scale=0.56, color=COLORS["muted"])
    npu_status = getattr(yolo, "final_npu_status", "NOT AVAILABLE")
    model_line = "CUSTOM MODEL" if model_info.custom_loaded else "COCO BASELINE"
    custom_line = "LOADED" if model_info.custom_loaded else "NOT LOADED"
    lines = [
        f"OpenVINO Device: {yolo.device}",
        f"NPU: {npu_status}",
        f"Model: {model_line}",
        f"Safety Profile: {args.class_profile.upper()}",
        f"UI Mode: {args.ui_mode.upper()}",
        f"Custom Model: {custom_line}",
        f"LiDAR: REAL  Three-Cam: ONLINE",
    ]
    x = 650
    for idx, line in enumerate(lines):
        put_text(canvas, line, (x + (idx % 3) * 310, 32 + (idx // 3) * 32), scale=0.50, color=COLORS["text"] if idx < 3 else COLORS["muted"])
    put_text(canvas, "devices=" + (",".join(openvino_devices) if openvino_devices else "none"), (650, 86), scale=0.38, color=COLORS["muted"])
    cv2.rectangle(canvas, (1600, 14), (1890, 78), color, 2, cv2.LINE_AA)
    put_text(canvas, risk.status, (1622, 46), scale=0.92, color=color, thickness=2)
    put_text(canvas, f"SCORE {risk.score:02d}  ACTION {risk.action}", (1622, 68), scale=0.42, color=COLORS["text"])


def _draw_camera_card(canvas: np.ndarray, cam: Any, result: FilteredDetections, tracks: list[TrackedDetection], stable: list[TrackedDetection], rect: tuple[int, int, int, int], yolo: Any, *, main: bool, v2: Any) -> None:
    x, y, w, h = rect
    fill_panel(canvas, rect)
    role = CAMERA_ROLES.get(cam.key, "")
    put_text(canvas, f"{CAMERA_LABELS.get(cam.key, cam.name)}  |  {role}", (x + 16, y + 30), scale=0.60 if main else 0.50, color=COLORS["text"], thickness=2)
    enabled = yolo.camera_states.get(cam.key).enabled if cam.key in yolo.camera_states else False
    put_text(canvas, f"CAM {cam.device}   YOLO {'ACTIVE' if enabled else 'DISABLED'}   DET {len(result.accepted)}   TRACK {len(stable)}/{len(tracks)}", (x + 16, y + 58), scale=0.44, color=COLORS["cyan"])
    if result.blocked_total:
        put_text(canvas, f"Filtered irrelevant classes: {result.blocked_total}", (x + w - 260, y + 58), scale=0.38, color=COLORS["gray"])
    image_rect = (x + 12, y + 72, w - 24, h - 84)
    meta = v2._draw_camera_image(canvas, cam, image_rect)
    if meta is not None:
        _draw_final_tracks(canvas, tracks, meta)
    panel_border(canvas, rect, COLORS["line"], 1)


def _draw_final_tracks(canvas: np.ndarray, tracks: list[TrackedDetection], meta: Any) -> None:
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
        base = CLASS_COLOR.get(track.class_name.lower(), COLORS["gray"])
        color = base if track.stable else tuple(int(max(30, c * 0.45)) for c in base)
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2 if track.stable else 1, cv2.LINE_AA)
        label = track.label if track.stable else f"{track.class_name} pending"
        size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
        cv2.rectangle(canvas, (x1, max(0, y1 - size[1] - 10)), (x1 + size[0] + 10, y1), (0, 0, 0), -1)
        put_text(canvas, label, (x1 + 5, y1 - 5), scale=0.48, color=color)


def _draw_situation(canvas: np.ndarray, rect: tuple[int, int, int, int], point_history: deque[tuple[float, LidarPoint]], summary: LidarSectorSummary, lidar_state: Any, ttc_info: dict[str, TTCState], risk: FinalRiskState, args: argparse.Namespace, lidar_runtime: Any, v2: Any) -> None:
    x, y, w, h = rect
    fill_panel(canvas, rect)
    radar = v2._render_radar([point for _, point in point_history], summary, lidar_state, risk.status, args, lidar_runtime, size=400)
    canvas[y + 24:y + 424, x + 24:x + 424] = radar
    _draw_risk_card(canvas, (x + 448, y + 24, w - 472, 400), risk)
    _draw_layers(canvas, (x + 24, y + 448, w - 48, h - 472), risk, lidar_state, ttc_info, args)
    panel_border(canvas, rect, COLORS["line"], 1)


def _draw_risk_card(canvas: np.ndarray, rect: tuple[int, int, int, int], risk: FinalRiskState) -> None:
    x, y, w, h = rect
    fill_panel(canvas, rect, COLORS["panel2"])
    color = STATUS_COLOR.get(risk.status, COLORS["unknown"])
    put_text(canvas, "RISK DECISION", (x + 16, y + 32), scale=0.62, color=COLORS["text"], thickness=2)
    lines = [
        f"STATUS: {risk.status}",
        f"SCORE: {risk.score} / 100",
        f"ACTION: {risk.action}",
        f"REASON: {risk.reason}",
        f"SECTOR: {risk.active_sector}",
        f"OBJECT: {risk.object_summary}",
        f"TTC: {risk.ttc_summary}",
    ]
    yy = y + 74
    for idx, line in enumerate(lines):
        line_color = color if idx == 0 else COLORS["text"]
        for chunk in wrap_text(line, 31):
            put_text(canvas, chunk, (x + 16, yy), scale=0.47, color=line_color, thickness=2 if idx == 0 else 1)
            yy += 28
    panel_border(canvas, rect, color, 1)


def _draw_layers(canvas: np.ndarray, rect: tuple[int, int, int, int], risk: FinalRiskState, lidar_state: Any, ttc_info: dict[str, TTCState], args: argparse.Namespace) -> None:
    x, y, w, h = rect
    fill_panel(canvas, rect, COLORS["panel2"])
    put_text(canvas, "ALGORITHM LAYERS", (x + 16, y + 30), scale=0.58, color=COLORS["text"], thickness=2)
    layer_lines = [
        f"Perception: {risk.perception_layer}",
        f"Tracking: {risk.tracking_layer}",
        f"LiDAR: {risk.lidar_layer}",
        f"TTC: {risk.ttc_layer}",
        f"Decision: {risk.decision_layer}",
    ]
    yy = y + 62
    for line in layer_lines:
        put_text(canvas, line[:95], (x + 16, yy), scale=0.42, color=COLORS["text"])
        yy += 24
    values = [("FRONT", lidar_state.front_mm), ("LEFT", lidar_state.left_mm), ("RIGHT", lidar_state.right_mm), ("BACK", lidar_state.back_mm)]
    col_w = w // 4
    for idx, (label, mm) in enumerate(values):
        xx = x + 16 + idx * col_w
        color = _distance_color(mm, args.warn_mm, args.danger_mm, args.critical_mm)
        put_text(canvas, label, (xx, y + h - 72), scale=0.42, color=COLORS["muted"])
        put_text(canvas, "n/a" if mm is None else f"{int(round(mm))} mm", (xx, y + h - 42), scale=0.54, color=color, thickness=2)
    panel_border(canvas, rect, COLORS["line"], 1)


def _draw_system(canvas: np.ndarray, rect: tuple[int, int, int, int], cameras: dict[str, Any], lidar_runtime: Any, filter_results: dict[str, FilteredDetections], tracks: dict[str, list[TrackedDetection]], stable_tracks: dict[str, list[TrackedDetection]], ttc_info: dict[str, TTCState], risk: FinalRiskState, yolo: Any, recorder: Any, model_info: ModelInfo, args: argparse.Namespace, elapsed_s: float, openvino_devices: list[str]) -> None:
    x, y, w, h = rect
    fill_panel(canvas, rect)
    put_text(canvas, "SYSTEM / ACCEPTANCE TELEMETRY", (x + 16, y + 30), scale=0.56, color=COLORS["text"], thickness=2)
    lines = [
        f"Camera FPS front={cameras['front'].fps:.1f} left={cameras['left'].fps:.1f} right={cameras['right'].fps:.1f} | YOLO FPS {yolo.fps:.1f}",
        f"LiDAR packets={lidar_runtime.packets_window}/s total={lidar_runtime.lidar.packets_received} points={lidar_runtime.points_window}/s total={lidar_runtime.lidar.points_received}",
        f"OpenVINO devices={','.join(openvino_devices) if openvino_devices else 'none'} | selected={yolo.device} | NPU={getattr(yolo, 'final_npu_status', 'NOT AVAILABLE')}",
        f"Model={model_info.description} | Custom training=NOT YET | Safety filter={args.class_profile}",
        f"Filtered irrelevant classes={_blocked_summary(filter_results)} | tracks stable/all={sum(len(v) for v in stable_tracks.values())}/{sum(len(v) for v in tracks.values())}",
        f"Record={'ON' if recorder.active else 'OFF'} frames={recorder.frames} elapsed={elapsed_s:.1f}s",
        f"Risk example: status={risk.status} score={risk.score} reason=\"{risk.reason}\" action=\"{risk.action}\"",
    ]
    if args.ui_mode == "debug":
        lines.extend(
            [
                f"DEBUG filtered_by_camera {_debug_filtered_summary(filter_results)}",
                f"DEBUG tracker {_track_debug_summary(tracks, stable_tracks)}",
                f"DEBUG TTC {_ttc_debug_summary(ttc_info)}",
            ]
        )
    yy = y + 62
    for line in lines:
        put_text(canvas, line[:118], (x + 16, yy), scale=0.42, color=COLORS["text"])
        yy += 24
    panel_border(canvas, rect, COLORS["line"], 1)


def _log_status(cameras: dict[str, Any], lidar_runtime: Any, lidar_state: Any, filter_results: dict[str, FilteredDetections], tracks: dict[str, list[TrackedDetection]], stable_tracks: dict[str, list[TrackedDetection]], risk: FinalRiskState, yolo: Any, model_info: ModelInfo) -> None:
    LOGGER.info(
        "timestamp=%.3f status=%s score=%d reason=%s action=%s front_fps=%.1f left_fps=%.1f right_fps=%.1f yolo_mode=%s openvino_device=%s npu_status=%s model=%s custom_model_loaded=%s yolo_fps=%.1f yolo_sched_camera=%s front_det=%d left_det=%d right_det=%d stable_tracks=%d blocked_count=%d filtered_classes=%s nearest_mm=%s front_mm=%s left_mm=%s right_mm=%s back_mm=%s lidar_packets=%d lidar_points=%d training_status=NOT_YET",
        time.time(),
        risk.status,
        risk.score,
        risk.reason,
        risk.action,
        cameras["front"].fps,
        cameras["left"].fps,
        cameras["right"].fps,
        yolo.display_mode,
        yolo.device,
        getattr(yolo, "final_npu_status", "NOT AVAILABLE"),
        model_info.description,
        model_info.custom_loaded,
        yolo.fps,
        getattr(yolo, "last_scheduled_camera", "none"),
        len(filter_results["front"].accepted),
        len(filter_results["left"].accepted),
        len(filter_results["right"].accepted),
        sum(len(v) for v in stable_tracks.values()),
        sum(result.blocked_total for result in filter_results.values()),
        _blocked_summary(filter_results),
        _mm_text(lidar_state.nearest_mm),
        _mm_text(lidar_state.front_mm),
        _mm_text(lidar_state.left_mm),
        _mm_text(lidar_state.right_mm),
        _mm_text(lidar_state.back_mm),
        lidar_runtime.packets_window,
        lidar_runtime.points_window,
    )


def _openvino_devices() -> list[str]:
    try:
        try:
            from openvino import Core
        except Exception:
            from openvino.runtime import Core
        return list(getattr(Core(), "available_devices", []))
    except Exception:
        return []


def _select_openvino_device(requested: str, prefer_npu: bool, available: list[str]) -> tuple[str, str]:
    npu_ready = "NPU" in available
    if requested == "AUTO":
        if prefer_npu and npu_ready:
            return "NPU", "READY"
        return "CPU", "NOT SELECTED" if npu_ready else "NOT AVAILABLE"
    if requested == "NPU":
        if npu_ready:
            return "NPU", "READY"
        LOGGER.warning("NPU requested but OpenVINO available_devices=%s. Falling back to CPU.", available)
        return "CPU", "NOT AVAILABLE"
    if requested in {"GPU", "CPU"}:
        return requested, "NOT SELECTED" if npu_ready else "NOT AVAILABLE"
    return "CPU", "NOT SELECTED" if npu_ready else "NOT AVAILABLE"


def _load_script_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _prune_points(history: deque[tuple[float, LidarPoint]], now_s: float) -> None:
    while history and now_s - history[0][0] > POINT_HISTORY_S:
        history.popleft()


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


def _debug_filtered_summary(results: dict[str, FilteredDetections]) -> str:
    parts: list[str] = []
    for key in CAMERA_ORDER:
        result = results.get(key, FilteredDetections())
        parts.append(f"{key}:accepted={len(result.accepted)},blocked={result.blocked_total},hidden={result.hidden_total}")
    return " | ".join(parts)


def _track_debug_summary(tracks: dict[str, list[TrackedDetection]], stable_tracks: dict[str, list[TrackedDetection]]) -> str:
    parts: list[str] = []
    for key in CAMERA_ORDER:
        parts.append(f"{key}:stable={len(stable_tracks.get(key, []))},all={len(tracks.get(key, []))}")
    return " | ".join(parts)


def _ttc_debug_summary(ttc_info: dict[str, TTCState]) -> str:
    if not ttc_info:
        return "none"
    parts: list[str] = []
    for sector in ("FRONT", "LEFT", "RIGHT", "BACK"):
        state = ttc_info.get(sector)
        if state is None:
            parts.append(f"{sector}:n/a")
            continue
        ttc = "n/a" if state.ttc_sec is None else f"{state.ttc_sec:.1f}s"
        parts.append(f"{sector}:speed={state.speed_mm_s:.0f}mm/s,ttc={ttc},samples={state.samples}")
    return " | ".join(parts)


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


def _mm_text(value_mm: float | None) -> str:
    return "n/a" if value_mm is None else str(int(round(value_mm)))


if __name__ == "__main__":
    raise SystemExit(main())

