#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cv2
import numpy as np

from visionguard.config import load_config, setup_logging
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.lidar.types import LidarPoint, LidarScan, LidarSectorSummary

LOGGER = logging.getLogger("visionguard_hud_threecam_lidar")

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
INFO_H = CANVAS_H - INFO_Y

REAR_W = 470
REAR_H = 264
REAR_Y = LOWER_Y + (LOWER_H - REAR_H) // 2
LEFT_X = 16
RIGHT_X = LEFT_X + REAR_W + 12
RADAR_SIZE = 300
RADAR_X = RIGHT_X + REAR_W + 12
RADAR_Y = LOWER_Y

WINDOW_NAME = "VisionGuard HUD - ThreeCam + LiDAR"
POINT_HISTORY_S = 0.55
MAX_RADAR_M = 3.0

STATUS_COLORS = {
    "SAFE": (40, 220, 90),
    "WARNING": (0, 220, 255),
    "DANGER": (40, 40, 235),
    "UNKNOWN": (150, 160, 170),
}


@dataclass
class CameraRuntime:
    name: str
    label: str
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


def main() -> int:
    parser = argparse.ArgumentParser(description="VisionGuard three-camera + T-MINI PLUS LiDAR HUD prototype.")
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default="/dev/ttyUSB0")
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
    args = parser.parse_args()

    _setup_logging()

    show_window = not args.headless
    if show_window and not _has_display():
        LOGGER.warning("No DISPLAY/WAYLAND_DISPLAY detected. Falling back to headless mode to avoid OpenCV window crashes.")
        show_window = False

    cameras = [
        CameraRuntime("front_main", "FRONT_MAIN", args.front),
        CameraRuntime("rear_left", "REAR_LEFT", args.left),
        CameraRuntime("rear_right", "REAR_RIGHT", args.right),
    ]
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

    LOGGER.info(
        "VisionGuard HUD start: front=%s left=%s right=%s lidar=%s baud=%d camera=%dx%d@%d %s scale=%.2f headless=%s seconds=%s min/warn/danger=%.0f/%.0f/%.0f angle_offset=%.1f",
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
        args.min_distance_mm,
        args.warn_mm,
        args.danger_mm,
        args.angle_offset_deg,
    )

    start_s = time.monotonic()
    last_report_s = start_s
    last_packets_total = 0
    last_points_total = 0
    last_summary = _empty_summary(args.angle_offset_deg)
    last_status = "UNKNOWN"

    try:
        now_s = time.monotonic()
        for cam in cameras:
            _try_open_camera(cam, args.width, args.height, args.fps, now_s)
        _try_open_lidar(lidar_runtime, now_s)

        while True:
            now_s = time.monotonic()
            elapsed_s = now_s - start_s
            if args.seconds > 0 and elapsed_s >= args.seconds:
                break

            for cam in cameras:
                _read_camera(cam, args.width, args.height, args.fps, now_s)

            _read_lidar(lidar_runtime, point_history, args.min_distance_mm, now_s)
            _prune_points(point_history, now_s)

            last_summary = _summarize_points(lidar_runtime.lidar, point_history, args.angle_offset_deg)
            last_status = _risk_status(last_summary, args.warn_mm, args.danger_mm)

            if show_window:
                canvas = _render_hud(cameras, lidar_runtime, point_history, last_summary, last_status, args)
                display = _scale_for_display(canvas, args.display_scale)
                cv2.imshow(WINDOW_NAME, display)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    LOGGER.info("OpenCV window requested exit")
                    break

            if now_s - last_report_s >= 1.0:
                dt = now_s - last_report_s
                for cam in cameras:
                    cam.fps = cam.frames_window / max(1e-6, dt)
                    cam.frames_window = 0
                packets_total = lidar_runtime.lidar.packets_received
                points_total = lidar_runtime.lidar.points_received
                lidar_runtime.packets_window = packets_total - last_packets_total
                lidar_runtime.points_window = points_total - last_points_total
                last_packets_total = packets_total
                last_points_total = points_total
                LOGGER.info(
                    "status=%s front_fps=%.1f left_fps=%.1f right_fps=%.1f nearest_mm=%s front_mm=%s left_mm=%s right_mm=%s back_mm=%s lidar_packets=%d lidar_points=%d total_packets=%d total_points=%d",
                    last_status,
                    cameras[0].fps,
                    cameras[1].fps,
                    cameras[2].fps,
                    _mm(last_summary.nearest_distance_m),
                    _mm(last_summary.front_min_m),
                    _mm(last_summary.left_min_m),
                    _mm(last_summary.right_min_m),
                    _mm(last_summary.rear_min_m),
                    lidar_runtime.packets_window,
                    lidar_runtime.points_window,
                    packets_total,
                    points_total,
                )
                last_report_s = now_s

    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    finally:
        elapsed_s = max(1e-6, time.monotonic() - start_s)
        for cam in cameras:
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
        "VisionGuard HUD stopped: elapsed=%.1fs status=%s avg_front_fps=%.1f avg_left_fps=%.1f avg_right_fps=%.1f nearest_mm=%s lidar_packets=%d lidar_points=%d bytes=%d",
        elapsed_s,
        last_status,
        cameras[0].frames_total / elapsed_s,
        cameras[1].frames_total / elapsed_s,
        cameras[2].frames_total / elapsed_s,
        _mm(last_summary.nearest_distance_m),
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
        _warn_throttled(cam, now_s, "Unable to open %s camera at %s", cam.name, cam.device)
        return
    fourcc = cv2.VideoWriter_fourcc(*FOURCC)
    cap.set(cv2.CAP_PROP_FOURCC, fourcc)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, int(width))
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, int(height))
    cap.set(cv2.CAP_PROP_FPS, int(fps))
    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    actual_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    cam.cap = cap
    cam.read_failures = 0
    LOGGER.info(
        "Opened %s %s requested=%dx%d@%d %s actual=%dx%d@%.1f",
        cam.name,
        cam.device,
        width,
        height,
        fps,
        FOURCC,
        actual_w,
        actual_h,
        actual_fps,
    )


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
    _warn_throttled(cam, now_s, "%s camera read failed at %s", cam.name, cam.device)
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


def _warn_throttled(cam: CameraRuntime, now_s: float, message: str, *args: object) -> None:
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
        LOGGER.info("T-MINI PLUS LiDAR opened: %s @ %d", runtime.lidar.port, runtime.lidar.baud)
    except Exception as exc:
        runtime.opened = False
        if now_s - runtime.last_warning_s >= 2.0:
            LOGGER.warning("T-MINI PLUS LiDAR open failed: %s", exc)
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
            LOGGER.warning("T-MINI PLUS LiDAR read failed: %s", exc)
            runtime.last_warning_s = now_s
        try:
            runtime.lidar.close()
        except Exception as close_exc:
            LOGGER.debug("Ignoring LiDAR close after read failure: %s", close_exc)
        return
    min_m = max(0.0, float(min_distance_mm) / 1000.0)
    for point in scan.points:
        if not point.valid or point.distance_m <= 0.0 or point.distance_m < min_m:
            continue
        history.append((now_s, point))


def _prune_points(history: deque[tuple[float, LidarPoint]], now_s: float) -> None:
    while history and now_s - history[0][0] > POINT_HISTORY_S:
        history.popleft()


def _summarize_points(lidar: TMiniPlusLidar, history: deque[tuple[float, LidarPoint]], angle_offset_deg: float) -> LidarSectorSummary:
    if not history:
        return _empty_summary(angle_offset_deg)
    scan = LidarScan(
        timestamp=time.time(),
        points=[point for _, point in history],
        source="visionguard_hud_point_history",
        mode="real",
        angle_offset_deg=angle_offset_deg,
    )
    return lidar.summarize_scan(scan)


def _empty_summary(angle_offset_deg: float) -> LidarSectorSummary:
    return LidarSectorSummary(source="visionguard_hud_point_history", mode="real", angle_offset_deg=angle_offset_deg)


def _risk_status(summary: LidarSectorSummary, warn_mm: float, danger_mm: float) -> str:
    nearest_mm = None if summary.nearest_distance_m is None else summary.nearest_distance_m * 1000.0
    if nearest_mm is None:
        return "UNKNOWN"
    if nearest_mm <= float(danger_mm):
        return "DANGER"
    if nearest_mm <= float(warn_mm):
        return "WARNING"
    return "SAFE"


def _render_hud(
    cameras: list[CameraRuntime],
    lidar_runtime: LidarRuntime,
    history: deque[tuple[float, LidarPoint]],
    summary: LidarSectorSummary,
    status: str,
    args: argparse.Namespace,
) -> np.ndarray:
    canvas = np.zeros((CANVAS_H, CANVAS_W, 3), dtype=np.uint8)
    canvas[:] = (12, 14, 18)

    _draw_status_bar(canvas, status)
    front = _camera_panel(cameras[0], CANVAS_W, FRONT_H, cover=True)
    canvas[STATUS_H:STATUS_H + FRONT_H, 0:CANVAS_W] = front
    _panel_label(canvas, f"FRONT_MAIN {cameras[0].device}", (18, STATUS_H + 34))
    _panel_label(canvas, "YOLO: RESERVED / OFF", (18, STATUS_H + 72), color=(170, 220, 255), width=330)

    left = _camera_panel(cameras[1], REAR_W, REAR_H, cover=False)
    right = _camera_panel(cameras[2], REAR_W, REAR_H, cover=False)
    canvas[REAR_Y:REAR_Y + REAR_H, LEFT_X:LEFT_X + REAR_W] = left
    canvas[REAR_Y:REAR_Y + REAR_H, RIGHT_X:RIGHT_X + REAR_W] = right
    _panel_border(canvas, LEFT_X, REAR_Y, REAR_W, REAR_H, (70, 80, 88), 1)
    _panel_border(canvas, RIGHT_X, REAR_Y, REAR_W, REAR_H, (70, 80, 88), 1)
    _panel_label(canvas, f"REAR_LEFT {cameras[1].device}", (LEFT_X + 12, REAR_Y + 28), width=310)
    _panel_label(canvas, f"REAR_RIGHT {cameras[2].device}", (RIGHT_X + 12, REAR_Y + 28), width=320)

    radar = _render_radar([point for _, point in history], summary, status, args, lidar_runtime)
    canvas[RADAR_Y:RADAR_Y + RADAR_SIZE, RADAR_X:RADAR_X + RADAR_SIZE] = radar
    _draw_info_bar(canvas, cameras, lidar_runtime, summary, status, args)
    _draw_risk_border(canvas, status)
    return canvas


def _draw_status_bar(canvas: np.ndarray, status: str) -> None:
    color = STATUS_COLORS.get(status, STATUS_COLORS["UNKNOWN"])
    cv2.rectangle(canvas, (0, 0), (CANVAS_W - 1, STATUS_H - 1), (24, 28, 34), -1)
    cv2.line(canvas, (0, STATUS_H - 1), (CANVAS_W - 1, STATUS_H - 1), (62, 70, 78), 1, cv2.LINE_AA)
    cv2.putText(canvas, "VisionGuard HUD", (28, 52), cv2.FONT_HERSHEY_SIMPLEX, 1.12, (240, 245, 250), 2, cv2.LINE_AA)
    cv2.putText(canvas, "THREE-CAM + LiDAR", (475, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.95, (210, 225, 235), 2, cv2.LINE_AA)
    cv2.rectangle(canvas, (1080, 16), (1252, 64), color, 2, cv2.LINE_AA)
    text_size, _ = cv2.getTextSize(status, cv2.FONT_HERSHEY_SIMPLEX, 0.82, 2)
    text_x = 1080 + (172 - text_size[0]) // 2
    cv2.putText(canvas, status, (text_x, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.82, color, 2, cv2.LINE_AA)


def _draw_info_bar(
    canvas: np.ndarray,
    cameras: list[CameraRuntime],
    lidar_runtime: LidarRuntime,
    summary: LidarSectorSummary,
    status: str,
    args: argparse.Namespace,
) -> None:
    cv2.rectangle(canvas, (0, INFO_Y), (CANVAS_W - 1, CANVAS_H - 1), (20, 23, 28), -1)
    color = STATUS_COLORS.get(status, STATUS_COLORS["UNKNOWN"])
    status_note = "LiDAR WAITING" if summary.nearest_distance_m is None else status
    line1 = (
        f"nearest={_mm(summary.nearest_distance_m)}  front={_mm(summary.front_min_m)}  "
        f"left={_mm(summary.left_min_m)}  right={_mm(summary.right_min_m)}  back={_mm(summary.rear_min_m)}"
    )
    line2 = (
        f"front_fps={cameras[0].fps:.1f}  left_fps={cameras[1].fps:.1f}  right_fps={cameras[2].fps:.1f}  "
        f"lidar_packets={lidar_runtime.packets_window}/s total={lidar_runtime.lidar.packets_received}  "
        f"lidar_points={lidar_runtime.points_window}/s total={lidar_runtime.lidar.points_received}  "
        f"min/warn/danger={int(args.min_distance_mm)}/{int(args.warn_mm)}/{int(args.danger_mm)}mm"
    )
    cv2.putText(canvas, status_note, (20, INFO_Y + 23), cv2.FONT_HERSHEY_SIMPLEX, 0.62, color, 2, cv2.LINE_AA)
    cv2.putText(canvas, line1, (210, INFO_Y + 23), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (232, 238, 242), 1, cv2.LINE_AA)
    cv2.putText(canvas, line2, (20, INFO_Y + 51), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (205, 215, 224), 1, cv2.LINE_AA)


def _render_radar(
    points: Iterable[LidarPoint],
    summary: LidarSectorSummary,
    status: str,
    args: argparse.Namespace,
    lidar_runtime: LidarRuntime,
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

    for angle, label, label_offset in (
        (0.0, "FRONT", (-28, 15)),
        (90.0, "LEFT", (10, 5)),
        (180.0, "BACK", (-25, -8)),
        (270.0, "RIGHT", (-55, 5)),
    ):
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
        x, y = _project_radar(point.angle_deg, point.distance_m, center, px_per_m)
        cv2.circle(radar, (x, y), 2, color, -1, cv2.LINE_AA)

    cv2.circle(radar, (center, center), 6, (235, 240, 245), -1, cv2.LINE_AA)
    cv2.arrowedLine(radar, (center, center), _project_radar(0.0, 0.34, center, px_per_m), (235, 240, 245), 2, cv2.LINE_AA, tipLength=0.35)
    cv2.putText(radar, "LiDAR RADAR", (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (238, 242, 245), 2, cv2.LINE_AA)
    cv2.putText(radar, f"offset {args.angle_offset_deg:.1f} deg", (12, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (155, 168, 178), 1, cv2.LINE_AA)
    if summary.nearest_distance_m is None:
        cv2.putText(radar, "LiDAR WAITING", (66, 158), cv2.FONT_HERSHEY_SIMPLEX, 0.58, STATUS_COLORS["UNKNOWN"], 2, cv2.LINE_AA)
    else:
        color = STATUS_COLORS.get(status, STATUS_COLORS["UNKNOWN"])
        cv2.putText(radar, f"{_mm(summary.nearest_distance_m)} mm", (96, 282), cv2.FONT_HERSHEY_SIMPLEX, 0.58, color, 2, cv2.LINE_AA)
    cv2.putText(radar, f"pkt {lidar_runtime.lidar.packets_received}", (12, 282), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (160, 174, 184), 1, cv2.LINE_AA)
    _panel_border(radar, 0, 0, RADAR_SIZE, RADAR_SIZE, STATUS_COLORS.get(status, STATUS_COLORS["UNKNOWN"]), 2)
    return radar


def _project_radar(angle_deg: float, distance_m: float, center: int, px_per_m: float) -> tuple[int, int]:
    distance = min(MAX_RADAR_M, max(0.0, float(distance_m)))
    angle = np.deg2rad(float(angle_deg) % 360.0)
    x = center - int(round(np.sin(angle) * distance * px_per_m))
    y = center - int(round(np.cos(angle) * distance * px_per_m))
    return x, y


def _camera_panel(cam: CameraRuntime, width: int, height: int, *, cover: bool) -> np.ndarray:
    if cam.last_frame is None:
        return _camera_lost_panel(cam, width, height)
    if cover:
        return resize_cover(cam.last_frame, width, height)
    return resize_keep_aspect(cam.last_frame, width, height)


def _camera_lost_panel(cam: CameraRuntime, width: int, height: int) -> np.ndarray:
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


def resize_keep_aspect(frame: np.ndarray, target_w: int, target_h: int) -> np.ndarray:
    canvas = np.zeros((target_h, target_w, 3), dtype=np.uint8)
    if frame is None or frame.size == 0:
        return canvas
    src_h, src_w = frame.shape[:2]
    if src_w <= 0 or src_h <= 0:
        return canvas
    scale = min(target_w / src_w, target_h / src_h)
    new_w = max(1, int(round(src_w * scale)))
    new_h = max(1, int(round(src_h * scale)))
    resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)
    x0 = (target_w - new_w) // 2
    y0 = (target_h - new_h) // 2
    canvas[y0:y0 + new_h, x0:x0 + new_w] = resized
    return canvas


def resize_cover(frame: np.ndarray, target_w: int, target_h: int) -> np.ndarray:
    if frame is None or frame.size == 0:
        return np.zeros((target_h, target_w, 3), dtype=np.uint8)
    src_h, src_w = frame.shape[:2]
    if src_w <= 0 or src_h <= 0:
        return np.zeros((target_h, target_w, 3), dtype=np.uint8)
    scale = max(target_w / src_w, target_h / src_h)
    new_w = max(1, int(round(src_w * scale)))
    new_h = max(1, int(round(src_h * scale)))
    resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)
    x0 = max(0, (new_w - target_w) // 2)
    y0 = max(0, (new_h - target_h) // 2)
    return resized[y0:y0 + target_h, x0:x0 + target_w].copy()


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


def _scale_for_display(canvas: np.ndarray, display_scale: float) -> np.ndarray:
    scale = max(0.1, float(display_scale))
    if abs(scale - 1.0) <= 1e-3:
        return canvas
    target_w = max(1, int(round(CANVAS_W * scale)))
    target_h = max(1, int(round(CANVAS_H * scale)))
    return cv2.resize(canvas, (target_w, target_h), interpolation=cv2.INTER_AREA)


def _has_display() -> bool:
    if sys.platform.startswith("linux"):
        return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    return True


def _mm(value_m: float | None) -> str:
    return "n/a" if value_m is None else str(int(round(value_m * 1000.0)))


if __name__ == "__main__":
    raise SystemExit(main())
