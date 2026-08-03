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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cv2
import numpy as np

from visionguard.config import load_config, setup_logging
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.lidar.types import LidarPoint, LidarScan, LidarSectorSummary

LOGGER = logging.getLogger("test_threecam_lidar_coexist")

FOURCC = "MJPG"
WIDTH = 1280
HEIGHT = 720
FPS = 30
MOSAIC_W = 1280
MOSAIC_H = 1080
FRONT_PANEL_H = 720
REAR_PANEL_W = 640
REAR_PANEL_H = 360


@dataclass
class CameraRuntime:
    name: str
    device: str
    cap: cv2.VideoCapture
    frames_total: int = 0
    frames_window: int = 0
    last_frame: np.ndarray | None = None


def main() -> int:
    parser = argparse.ArgumentParser(description="Standalone coexistence test for three USB cameras + T-MINI PLUS LiDAR.")
    parser.add_argument("--seconds", type=float, default=30.0)
    view = parser.add_mutually_exclusive_group()
    view.add_argument("--show", action="store_true", help="Show OpenCV three-camera mosaic")
    view.add_argument("--headless", action="store_true", help="Print logs only, no OpenCV window")
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default="/dev/ttyUSB0")
    parser.add_argument("--baud", type=int, default=230400)
    parser.add_argument("--min-distance-mm", type=float, default=250.0)
    parser.add_argument("--display-scale", type=float, default=1.0, help="Scale the 1280x1080 display window, e.g. 0.75 -> 960x810")
    args = parser.parse_args()

    config = load_config()
    setup_logging(config)
    show = bool(args.show)
    if show and not _has_display():
        LOGGER.warning("No DISPLAY detected. Falling back to --headless to avoid OpenCV Qt crash.")
        show = False
    if args.headless:
        show = False

    cameras: list[CameraRuntime] = []
    lidar = TMiniPlusLidar(
        port=args.lidar_port,
        baud=args.baud,
        mode="real",
        timeout=0.02,
        scenario="clear_room",
        angle_offset_deg=0.0,
        max_distance_m=12.0,
        smoothing_alpha=None,
        history_size=1,
    )
    point_window: list[LidarPoint] = []
    last_packets = 0
    last_points = 0
    start = time.time()
    last_report = start
    LOGGER.info(
        "ThreeCam+LiDAR coexist test start: front=%s left=%s right=%s lidar=%s baud=%d seconds=%.1f show=%s min_distance=%.0fmm display_scale=%.2f",
        args.front,
        args.left,
        args.right,
        args.lidar_port,
        args.baud,
        args.seconds,
        show,
        args.min_distance_mm,
        args.display_scale,
    )
    try:
        cameras = [
            _open_camera("front_main", args.front),
            _open_camera("rear_left", args.left),
            _open_camera("rear_right", args.right),
        ]
        lidar.open()
        while True:
            now = time.time()
            if args.seconds > 0 and now - start >= args.seconds:
                break
            for cam in cameras:
                ok, frame = cam.cap.read()
                if ok and frame is not None:
                    cam.last_frame = frame
                    cam.frames_total += 1
                    cam.frames_window += 1
            try:
                scan = lidar.read_scan()
                point_window.extend(_valid_points(scan, args.min_distance_mm))
            except Exception as exc:
                LOGGER.warning("LiDAR read failed: %s", exc)
            if show:
                mosaic = _make_mosaic(cameras, lidar, point_window, args.min_distance_mm, args.display_scale)
                cv2.imshow("VisionGuard ThreeCam + LiDAR Coexist", mosaic)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    LOGGER.info("OpenCV window requested exit")
                    break
            if now - last_report >= 1.0:
                summary = _summarize_points(lidar, point_window)
                packets_delta = lidar.packets_received - last_packets
                points_delta = lidar.points_received - last_points
                front_fps = _pop_fps(cameras[0], now - last_report)
                left_fps = _pop_fps(cameras[1], now - last_report)
                right_fps = _pop_fps(cameras[2], now - last_report)
                LOGGER.info(
                    "front_fps=%.1f left_fps=%.1f right_fps=%.1f lidar_packets=%d lidar_points=%d nearest_mm=%s front_mm=%s left_mm=%s right_mm=%s back_mm=%s",
                    front_fps,
                    left_fps,
                    right_fps,
                    packets_delta,
                    points_delta,
                    _mm(summary.nearest_distance_m),
                    _mm(summary.front_min_m),
                    _mm(summary.left_min_m),
                    _mm(summary.right_min_m),
                    _mm(summary.rear_min_m),
                )
                last_packets = lidar.packets_received
                last_points = lidar.points_received
                point_window = []
                last_report = now
    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    except Exception as exc:
        LOGGER.error("ThreeCam+LiDAR coexist test failed: %s", exc)
        return 1
    finally:
        for cam in cameras:
            try:
                cam.cap.release()
            except Exception as exc:
                LOGGER.debug("Ignoring release error for %s: %s", cam.name, exc)
        try:
            lidar.close()
        except Exception as exc:
            LOGGER.debug("Ignoring LiDAR close error: %s", exc)
        if show:
            try:
                cv2.destroyAllWindows()
            except Exception as exc:
                LOGGER.debug("Ignoring OpenCV cleanup error: %s", exc)
    LOGGER.info(
        "ThreeCam+LiDAR coexist test stopped: front_frames=%d left_frames=%d right_frames=%d lidar_packets=%d lidar_points=%d bytes=%d",
        cameras[0].frames_total if len(cameras) > 0 else 0,
        cameras[1].frames_total if len(cameras) > 1 else 0,
        cameras[2].frames_total if len(cameras) > 2 else 0,
        lidar.packets_received,
        lidar.points_received,
        lidar.bytes_received,
    )
    return 0


def _open_camera(name: str, device: str) -> CameraRuntime:
    cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
    if not cap.isOpened():
        raise RuntimeError(f"Unable to open {name} camera at {device}")
    fourcc = cv2.VideoWriter_fourcc(*FOURCC)
    cap.set(cv2.CAP_PROP_FOURCC, fourcc)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
    cap.set(cv2.CAP_PROP_FPS, FPS)
    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    actual_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    LOGGER.info("Opened %s %s requested=%dx%d@%d %s actual=%dx%d@%.1f", name, device, WIDTH, HEIGHT, FPS, FOURCC, actual_w, actual_h, actual_fps)
    return CameraRuntime(name=name, device=device, cap=cap)


def _valid_points(scan: LidarScan, min_distance_mm: float) -> list[LidarPoint]:
    min_m = max(0.0, min_distance_mm / 1000.0)
    return [p for p in scan.points if p.valid and p.distance_m >= min_m]


def _summarize_points(lidar: TMiniPlusLidar, points: list[LidarPoint]) -> LidarSectorSummary:
    scan = LidarScan(time.time(), points, source="threecam_lidar_window", mode="real", angle_offset_deg=lidar.angle_offset_deg)
    return lidar.summarize_scan(scan)


def _pop_fps(cam: CameraRuntime, dt: float) -> float:
    fps = cam.frames_window / max(1e-6, dt)
    cam.frames_window = 0
    return fps


def _make_mosaic(cameras: list[CameraRuntime], lidar: TMiniPlusLidar, points: list[LidarPoint], min_distance_mm: float, display_scale: float) -> np.ndarray:
    canvas = np.zeros((MOSAIC_H, MOSAIC_W, 3), dtype=np.uint8)
    front_cam = cameras[0] if len(cameras) > 0 else None
    left_cam = cameras[1] if len(cameras) > 1 else None
    right_cam = cameras[2] if len(cameras) > 2 else None
    front = _frame_or_placeholder(front_cam, MOSAIC_W, FRONT_PANEL_H)
    left = _frame_or_placeholder(left_cam, REAR_PANEL_W, REAR_PANEL_H)
    right = _frame_or_placeholder(right_cam, REAR_PANEL_W, REAR_PANEL_H)
    canvas[0:FRONT_PANEL_H, 0:MOSAIC_W] = front
    canvas[FRONT_PANEL_H:MOSAIC_H, 0:REAR_PANEL_W] = left
    canvas[FRONT_PANEL_H:MOSAIC_H, REAR_PANEL_W:MOSAIC_W] = right
    _label(canvas, f"FRONT_MAIN {front_cam.device if front_cam else ''}", (16, 34))
    _label(canvas, f"REAR_LEFT {left_cam.device if left_cam else ''}", (16, FRONT_PANEL_H + 34))
    _label(canvas, f"REAR_RIGHT {right_cam.device if right_cam else ''}", (REAR_PANEL_W + 16, FRONT_PANEL_H + 34))
    summary = _summarize_points(lidar, points)
    text = f"LiDAR nearest={_mm(summary.nearest_distance_m)}mm front={_mm(summary.front_min_m)} left={_mm(summary.left_min_m)} right={_mm(summary.right_min_m)} back={_mm(summary.rear_min_m)} min={int(min_distance_mm)}mm"
    cv2.rectangle(canvas, (10, FRONT_PANEL_H - 42), (MOSAIC_W - 10, FRONT_PANEL_H - 10), (0, 0, 0), -1)
    cv2.putText(canvas, text, (18, FRONT_PANEL_H - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 255, 255), 2, cv2.LINE_AA)
    scale = max(0.1, float(display_scale))
    if abs(scale - 1.0) > 1e-3:
        target_w = max(1, int(round(MOSAIC_W * scale)))
        target_h = max(1, int(round(MOSAIC_H * scale)))
        canvas = cv2.resize(canvas, (target_w, target_h), interpolation=cv2.INTER_AREA)
    return canvas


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


def _frame_or_placeholder(cam: CameraRuntime | None, width: int, height: int) -> np.ndarray:
    if cam is None or cam.last_frame is None:
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        cv2.putText(frame, "NO FRAME", (30, height // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2, cv2.LINE_AA)
        return frame
    return resize_keep_aspect(cam.last_frame, width, height)


def _label(frame: np.ndarray, text: str, origin: tuple[int, int]) -> None:
    x, y = origin
    cv2.rectangle(frame, (x - 6, y - 24), (x + 380, y + 8), (0, 0, 0), -1)
    cv2.putText(frame, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (255, 255, 255), 2, cv2.LINE_AA)


def _has_display() -> bool:
    if sys.platform.startswith("linux"):
        return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    return True


def _mm(value_m: float | None) -> str:
    return "n/a" if value_m is None else str(int(round(value_m * 1000.0)))


if __name__ == "__main__":
    raise SystemExit(main())
