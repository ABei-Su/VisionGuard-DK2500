#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import logging
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.config import load_config, setup_logging
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.lidar.types import LidarPoint, LidarScan

LOGGER = logging.getLogger("test_tmini_plus_lidar")


def main() -> int:
    parser = argparse.ArgumentParser(description="Test T-MINI PLUS USB-UART LiDAR independently.")
    parser.add_argument("--mode", choices=("mock", "real"), default="mock")
    parser.add_argument("--port", default="/dev/ttyUSB0")
    parser.add_argument("--baud", type=int, default=230400)
    parser.add_argument("--seconds", type=float, default=None, help="Run time in seconds; preferred for real bring-up")
    parser.add_argument("--frames", type=int, default=100, help="Compatibility mode when --seconds is omitted")
    parser.add_argument("--duration", type=float, default=0.0, help="Deprecated alias for --seconds")
    parser.add_argument("--scenario", default="clear_room")
    parser.add_argument("--output", default="")
    parser.add_argument("--plot", default="")
    parser.add_argument("--no-plot", action="store_true")
    parser.add_argument("--angle-offset", type=float, default=None, help="Override lidar.angle_offset_deg for calibration testing")
    parser.add_argument("--max-distance", type=float, default=None, help="Override max valid distance in meters")
    args = parser.parse_args()

    config = load_config()
    setup_logging(config)
    lidar_cfg = dict(config.get("lidar", {}))
    if args.angle_offset is not None:
        lidar_cfg["angle_offset_deg"] = args.angle_offset
    if args.max_distance is not None:
        lidar_cfg["max_distance_m"] = args.max_distance

    seconds = args.seconds if args.seconds is not None else float(args.duration or 0.0)
    frame_limit = max(1, int(args.frames)) if seconds <= 0 else 0

    lidar = TMiniPlusLidar(
        port=args.port,
        baud=args.baud,
        mode=args.mode,
        timeout=float(lidar_cfg.get("timeout", lidar_cfg.get("timeout_s", 0.2))),
        scenario=args.scenario,
        scan_hz=float(lidar_cfg.get("scan_hz", 10)),
        angle_offset_deg=float(lidar_cfg.get("angle_offset_deg", 0)),
        max_distance_m=float(lidar_cfg.get("max_distance_m", 12.0)),
        min_quality=lidar_cfg.get("min_quality"),
        smoothing_alpha=None,
        history_size=1,
    )

    rows: list[dict[str, Any]] = []
    frames = 0
    last_scan: LidarScan | None = None
    LOGGER.info("T-MINI PLUS test mode=%s port=%s baud=%d seconds=%s scenario=%s", args.mode, args.port, args.baud, seconds or "frames", args.scenario)
    try:
        lidar.open()
        start = time.time()
        next_report = start + 1.0
        window_points: list[LidarPoint] = []
        window_packets_start = lidar.packets_received
        window_points_start = lidar.points_received
        while True:
            now = time.time()
            if seconds > 0 and now - start >= seconds:
                break
            if frame_limit and frames >= frame_limit:
                break
            scan = lidar.read_scan()
            frames += 1
            last_scan = scan
            window_points.extend(scan.points)
            if now >= next_report:
                row = _report_window(lidar, start, window_packets_start, window_points_start, window_points, args.mode)
                rows.append(row)
                window_points = []
                window_packets_start = lidar.packets_received
                window_points_start = lidar.points_received
                next_report += 1.0
            if args.mode == "mock":
                time.sleep(1.0 / max(1.0, lidar.scan_hz))
            elif not scan.points:
                time.sleep(0.01)
        if window_points or not rows:
            rows.append(_report_window(lidar, start, window_packets_start, window_points_start, window_points, args.mode))
        if args.output:
            _write_csv(ROOT / args.output if not Path(args.output).is_absolute() else Path(args.output), rows)
        if args.plot and not args.no_plot and last_scan is not None:
            _write_plot(ROOT / args.plot if not Path(args.plot).is_absolute() else Path(args.plot), last_scan)
    except Exception as exc:
        LOGGER.error("T-MINI PLUS LiDAR test failed: %s", exc)
        return 1
    finally:
        lidar.close()
    total_packets = sum(int(row.get("packets", 0)) for row in rows)
    total_points = sum(int(row.get("points", 0)) for row in rows)
    LOGGER.info("PASS T-MINI PLUS LiDAR test complete: frames=%d packets=%d points=%d bytes=%d", frames, total_packets, total_points, lidar.bytes_received)
    return 0


def _report_window(
    lidar: TMiniPlusLidar,
    start_s: float,
    packets_start: int,
    points_start: int,
    points: list[LidarPoint],
    mode: str,
) -> dict[str, Any]:
    scan = LidarScan(time.time(), points, source=f"tmini_plus_{mode}_window", mode=mode, angle_offset_deg=lidar.angle_offset_deg)
    summary = lidar.summarize_scan(scan)
    packets = lidar.packets_received - packets_start if mode == "real" else max(1, len(points) // max(1, lidar.points_per_scan))
    parsed_points = lidar.points_received - points_start if mode == "real" else len(points)
    row = {
        "t_s": round(time.time() - start_s, 2),
        "packets": packets,
        "points": parsed_points,
        "nearest_mm": _mm(summary.nearest_distance_m),
        "front_mm": _mm(summary.front_min_m),
        "left_mm": _mm(summary.left_min_m),
        "right_mm": _mm(summary.right_min_m),
        "back_mm": _mm(summary.rear_min_m),
        "valid_points": summary.valid_points,
        "bytes_total": lidar.bytes_received,
    }
    LOGGER.info(
        "t=%.1fs packets=%d points=%d nearest_mm=%s front_mm=%s left_mm=%s right_mm=%s back_mm=%s valid=%d bytes=%d",
        row["t_s"], row["packets"], row["points"], row["nearest_mm"], row["front_mm"], row["left_mm"], row["right_mm"], row["back_mm"], row["valid_points"], row["bytes_total"],
    )
    return row


def _mm(value_m: float | None) -> str:
    return "n/a" if value_m is None else str(int(round(value_m * 1000.0)))


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0].keys()) if rows else ["t_s"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    LOGGER.info("CSV saved: %s", path)


def _write_plot(path: Path, scan: LidarScan) -> None:
    try:
        import matplotlib.pyplot as plt
    except Exception as exc:
        LOGGER.warning("matplotlib unavailable; skip LiDAR plot: %s", exc)
        return
    import math
    valid = [p for p in scan.points if p.valid and p.distance_m > 0]
    xs = [p.distance_m * math.sin(math.radians(p.angle_deg)) for p in valid]
    ys = [p.distance_m * math.cos(math.radians(p.angle_deg)) for p in valid]
    path.parent.mkdir(parents=True, exist_ok=True)
    plt.figure(figsize=(6, 6))
    plt.scatter(xs, ys, s=5)
    plt.title("T-MINI PLUS LiDAR scan")
    plt.axis("equal")
    plt.grid(True)
    plt.savefig(path)
    plt.close()
    LOGGER.info("Plot saved: %s", path)


if __name__ == "__main__":
    raise SystemExit(main())
