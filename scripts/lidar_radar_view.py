#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from collections import deque
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cv2
import numpy as np

from visionguard.config import load_config, setup_logging
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.lidar.types import LidarPoint, LidarScan, LidarSectorSummary

LOGGER = logging.getLogger("lidar_radar_view")

CANVAS_SIZE = 600
CENTER = CANVAS_SIZE // 2
MAX_DISPLAY_M = 3.0
PX_PER_M = (CANVAS_SIZE * 0.44) / MAX_DISPLAY_M
WINDOW_NAME = "VisionGuard T-MINI PLUS Radar View"
RISK_COLORS = {
    "SAFE": (40, 210, 80),
    "WARNING": (0, 210, 255),
    "DANGER": (40, 40, 235),
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Standalone OpenCV radar view for T-MINI PLUS LiDAR.")
    parser.add_argument("--mode", choices=("real", "mock"), default="mock")
    parser.add_argument("--port", default="/dev/ttyUSB0")
    parser.add_argument("--baud", type=int, default=230400)
    parser.add_argument("--min-distance-mm", type=float, default=180.0)
    parser.add_argument("--warn-mm", type=float, default=1000.0)
    parser.add_argument("--danger-mm", type=float, default=500.0)
    parser.add_argument("--angle-offset-deg", type=float, default=0.0)
    parser.add_argument("--scenario", default="clear_room", help="Mock scenario name")
    parser.add_argument("--seconds", type=float, default=None, help="Optional auto-exit seconds; 0 means run until q")
    args = parser.parse_args()

    config = load_config()
    setup_logging(config)
    noninteractive = not sys.stdin.isatty()
    seconds = args.seconds
    if seconds is None:
        seconds = 3.0 if noninteractive else 0.0
    show_window = _has_display()
    if not show_window:
        LOGGER.warning("No DISPLAY detected. Running headless text mode; use a desktop terminal for OpenCV window.")

    lidar = TMiniPlusLidar(
        port=args.port,
        baud=args.baud,
        mode=args.mode,
        timeout=0.2,
        scenario=args.scenario,
        scan_hz=10.0,
        angle_offset_deg=args.angle_offset_deg,
        max_distance_m=12.0,
        smoothing_alpha=None,
        history_size=1,
    )
    point_history: deque[tuple[float, LidarPoint]] = deque(maxlen=12000)
    LOGGER.info(
        "LiDAR radar view mode=%s port=%s baud=%d min=%.0fmm warn=%.0fmm danger=%.0fmm angle_offset=%.1f seconds=%s",
        args.mode,
        args.port,
        args.baud,
        args.min_distance_mm,
        args.warn_mm,
        args.danger_mm,
        args.angle_offset_deg,
        "until q" if seconds <= 0 else f"{seconds:.1f}",
    )
    frames = 0
    start = time.time()
    last_log_s = 0.0
    try:
        lidar.open()
        while True:
            now = time.time()
            if seconds > 0 and now - start >= seconds:
                break
            scan = lidar.read_scan()
            frames += 1
            _update_history(point_history, scan, now, args.min_distance_mm)
            merged = LidarScan(
                timestamp=now,
                points=[point for _, point in point_history],
                scan_hz=scan.scan_hz,
                source=scan.source,
                mode=scan.mode,
                angle_offset_deg=args.angle_offset_deg,
                packet_count=scan.packet_count,
                raw_bytes=scan.raw_bytes,
            )
            summary = lidar.summarize_scan(merged)
            status = _risk_status(summary, args.warn_mm, args.danger_mm)
            canvas = _render(summary, merged.points, status, args, lidar)
            elapsed = now - start
            if elapsed - last_log_s >= 1.0:
                LOGGER.info(
                    "status=%s packets=%d points=%d nearest=%s front=%s left=%s right=%s back=%s bytes=%d",
                    status,
                    lidar.packets_received,
                    lidar.points_received if args.mode == "real" else len(merged.points),
                    _mm(summary.nearest_distance_m),
                    _mm(summary.front_min_m),
                    _mm(summary.left_min_m),
                    _mm(summary.right_min_m),
                    _mm(summary.rear_min_m),
                    lidar.bytes_received,
                )
                last_log_s = elapsed
            if show_window:
                cv2.imshow(WINDOW_NAME, canvas)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    break
            elif noninteractive:
                time.sleep(0.02)
            else:
                time.sleep(0.05)
    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    except Exception as exc:
        LOGGER.error("LiDAR radar view failed: %s", exc)
        return 1
    finally:
        lidar.close()
        if show_window:
            cv2.destroyAllWindows()
    LOGGER.info("LiDAR radar view stopped: frames=%d packets=%d points=%d bytes=%d", frames, lidar.packets_received, lidar.points_received, lidar.bytes_received)
    return 0


def _has_display() -> bool:
    if sys.platform.startswith("linux"):
        return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    return True


def _update_history(history: deque[tuple[float, LidarPoint]], scan: LidarScan, now: float, min_distance_mm: float) -> None:
    if scan.mode == "mock":
        history.clear()
    min_m = max(0.0, float(min_distance_mm) / 1000.0)
    for point in scan.points:
        if not point.valid or point.distance_m < min_m or point.distance_m <= 0:
            continue
        history.append((now, point))
    horizon_s = 0.45 if scan.mode == "real" else 2.0
    while history and now - history[0][0] > horizon_s:
        history.popleft()


def _render(summary: LidarSectorSummary, points: Iterable[LidarPoint], status: str, args: argparse.Namespace, lidar: TMiniPlusLidar) -> np.ndarray:
    canvas = np.zeros((CANVAS_SIZE, CANVAS_SIZE, 3), dtype=np.uint8)
    canvas[:] = (12, 18, 24)
    _draw_grid(canvas)
    _draw_points(canvas, points, args.warn_mm, args.danger_mm)
    _draw_center(canvas)
    _draw_text_panel(canvas, summary, status, args, lidar)
    if status == "DANGER":
        cv2.rectangle(canvas, (2, 2), (CANVAS_SIZE - 3, CANVAS_SIZE - 3), RISK_COLORS["DANGER"], 4)
    return canvas


def _draw_grid(canvas: np.ndarray) -> None:
    grid_color = (70, 80, 88)
    for meters in (1, 2, 3):
        radius = int(meters * PX_PER_M)
        cv2.circle(canvas, (CENTER, CENTER), radius, grid_color, 1, cv2.LINE_AA)
        cv2.putText(canvas, f"{meters}m", (CENTER + radius + 4, CENTER - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (130, 140, 148), 1, cv2.LINE_AA)
    for angle, label in ((0, "FRONT"), (90, "LEFT"), (180, "BACK"), (270, "RIGHT")):
        x, y = _project(angle, MAX_DISPLAY_M)
        cv2.line(canvas, (CENTER, CENTER), (x, y), (80, 95, 105), 1, cv2.LINE_AA)
        lx, ly = _project(angle, MAX_DISPLAY_M * 1.06)
        cv2.putText(canvas, label, (lx - 26, ly + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (170, 185, 195), 1, cv2.LINE_AA)


def _draw_points(canvas: np.ndarray, points: Iterable[LidarPoint], warn_mm: float, danger_mm: float) -> None:
    warn_m = warn_mm / 1000.0
    danger_m = danger_mm / 1000.0
    for point in points:
        if not point.valid or point.distance_m <= 0:
            continue
        if point.distance_m > MAX_DISPLAY_M:
            continue
        color = (70, 210, 80)
        if point.distance_m <= danger_m:
            color = RISK_COLORS["DANGER"]
        elif point.distance_m <= warn_m:
            color = RISK_COLORS["WARNING"]
        x, y = _project(point.angle_deg, point.distance_m)
        cv2.circle(canvas, (x, y), 2, color, -1, cv2.LINE_AA)


def _draw_center(canvas: np.ndarray) -> None:
    cv2.circle(canvas, (CENTER, CENTER), 6, (230, 230, 230), -1, cv2.LINE_AA)
    arrow_tip = _project(0, 0.32)
    cv2.arrowedLine(canvas, (CENTER, CENTER), arrow_tip, (230, 230, 230), 2, cv2.LINE_AA, tipLength=0.35)


def _draw_text_panel(canvas: np.ndarray, summary: LidarSectorSummary, status: str, args: argparse.Namespace, lidar: TMiniPlusLidar) -> None:
    color = RISK_COLORS.get(status, RISK_COLORS["SAFE"])
    cv2.putText(canvas, f"T-MINI PLUS [{args.mode.upper()}]", (14, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.68, (235, 240, 245), 2, cv2.LINE_AA)
    cv2.putText(canvas, status, (430, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.78, color, 2, cv2.LINE_AA)
    lines = [
        f"nearest: {_mm(summary.nearest_distance_m)} mm @ {_angle(summary.nearest_angle_deg)} deg",
        f"front:   {_mm(summary.front_min_m)} mm",
        f"left:    {_mm(summary.left_min_m)} mm",
        f"right:   {_mm(summary.right_min_m)} mm",
        f"back:    {_mm(summary.rear_min_m)} mm",
        f"min/warn/danger: {int(args.min_distance_mm)}/{int(args.warn_mm)}/{int(args.danger_mm)} mm",
        f"packets: {lidar.packets_received}  points: {lidar.points_received}",
        f"bytes: {lidar.bytes_received}",
    ]
    y = 462
    for line in lines:
        cv2.putText(canvas, line, (14, y), cv2.FONT_HERSHEY_SIMPLEX, 0.47, (220, 230, 235), 1, cv2.LINE_AA)
        y += 19
    cv2.putText(canvas, "q / Q / Esc exit", (430, 584), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (150, 160, 168), 1, cv2.LINE_AA)


def _project(angle_deg: float, distance_m: float) -> tuple[int, int]:
    distance = min(MAX_DISPLAY_M, max(0.0, float(distance_m)))
    angle = np.deg2rad(float(angle_deg) % 360.0)
    x = CENTER - int(np.sin(angle) * distance * PX_PER_M)
    y = CENTER - int(np.cos(angle) * distance * PX_PER_M)
    return x, y


def _risk_status(summary: LidarSectorSummary, warn_mm: float, danger_mm: float) -> str:
    nearest_mm = None if summary.nearest_distance_m is None else summary.nearest_distance_m * 1000.0
    if nearest_mm is None:
        return "SAFE"
    if nearest_mm <= danger_mm:
        return "DANGER"
    if nearest_mm <= warn_mm:
        return "WARNING"
    return "SAFE"


def _mm(value_m: float | None) -> str:
    return "n/a" if value_m is None else str(int(round(value_m * 1000.0)))


def _angle(value: float | None) -> str:
    return "n/a" if value is None else str(int(round(value)))


if __name__ == "__main__":
    raise SystemExit(main())
