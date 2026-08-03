#!/usr/bin/env python3
"""Helmet-mounted LiDAR angle and sector check."""

from __future__ import annotations

import argparse
import sys
import time
from typing import Any

from helmet_mount_common import (
    CONFIG_PATH,
    LIDAR_DIR,
    LIDAR_PORT,
    LOG_DIR,
    load_config,
    save_config,
    iso_now,
    ts,
    write_json,
    write_log,
    write_md,
)

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore
    np = None  # type: ignore


def main() -> int:
    args = parse_args()
    stamp = ts()
    LIDAR_DIR.mkdir(parents=True, exist_ok=True)
    samples: list[dict[str, Any]] = []
    error = ""
    packets = 0
    points = 0
    bytes_seen = 0
    latest_summary: dict[str, Any] = {}
    plot_points: list[tuple[float, float, bool]] = []
    lidar = None
    try:
        from visionguard.lidar.tmini_plus import TMiniPlusLidar

        lidar = TMiniPlusLidar(port=args.port, baud=args.baud, mode="real", timeout=0.05, angle_offset_deg=args.angle_offset_deg, history_size=1)
        lidar.open()
        start = time.monotonic()
        while time.monotonic() - start < args.seconds:
            scan = lidar.read_scan()
            if not getattr(scan, "packet_count", 0) and not getattr(scan, "points", None):
                time.sleep(0.01)
                continue
            summary = lidar.summarize_scan(scan)
            packets += int(getattr(scan, "packet_count", 0) or 0)
            points += len(scan.points)
            bytes_seen += int(getattr(scan, "raw_bytes", 0) or 0)
            latest_summary = summary_to_dict(summary)
            samples.append(latest_summary)
            for point in scan.points[-400:]:
                plot_points.append((float(point.angle_deg), float(point.distance_m or 0.0), bool(point.valid)))
                if len(plot_points) > 2500:
                    plot_points = plot_points[-2500:]
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        if lidar is not None:
            try:
                lidar.close()
            except Exception:
                pass
    if not latest_summary and samples:
        latest_summary = samples[-1]
    status, reasons = evaluate(error, packets, points, latest_summary)
    sector_png = LIDAR_DIR / f"lidar_sector_{stamp}.png"
    draw_lidar_plot(sector_png, plot_points, latest_summary, args.angle_offset_deg)
    config_backup = None
    config_written = False
    if args.write_config and status != "FAIL":
        config = load_config()
        item = config.setdefault("lidar", {})
        item.update(
            {
                "enabled": True,
                "port": args.port,
                "baud": args.baud,
                "mount_angle_offset_deg": float(args.angle_offset_deg),
                "zero_calibrated": True,
            }
        )
        config_backup = save_config(config)
        config_written = True
    data = {
        "generated_by": "visionguard_helmet_lidar_mount_check.py",
        "timestamp": iso_now(),
        "status": status,
        "reasons": reasons,
        "port": args.port,
        "baud": args.baud,
        "seconds": args.seconds,
        "angle_offset_deg": args.angle_offset_deg,
        "packets": packets,
        "points": points,
        "bytes": bytes_seen,
        "nearest": latest_summary.get("nearest_distance_m"),
        "front": latest_summary.get("front_min_m"),
        "left": latest_summary.get("left_min_m"),
        "right": latest_summary.get("right_min_m"),
        "back": latest_summary.get("rear_min_m"),
        "latest_summary": latest_summary,
        "sector_png": str(sector_png),
        "config_path": str(CONFIG_PATH),
        "config_written": config_written,
        "config_backup": str(config_backup) if config_backup else None,
        "lidar_driver_modified": False,
        "open_field_validation_claimed": False,
    }
    json_path = LIDAR_DIR / f"lidar_mount_{stamp}.json"
    md_path = LIDAR_DIR / f"lidar_mount_{stamp}.md"
    log_path = LOG_DIR / f"lidar_mount_{stamp}.txt"
    write_json(json_path, data)
    write_log(log_path, data)
    write_md(
        md_path,
        "VisionGuard Helmet LiDAR Mount Check",
        data,
        [
            "",
            "## Manual Sector Procedure",
            "",
            "- Place an obstacle directly in front of the helmet and verify the front sector is nearest.",
            "- Repeat for left, right, and back.",
            "- If sectors are rotated, rerun with `--angle-offset-deg`.",
            "- Only use `--write-config` after the operator confirms the sector mapping.",
            "- This is indoor helmet-mount sector validation, not open-field LiDAR validation.",
        ],
    )
    print(f"HELMET_LIDAR_MOUNT_{status}")
    print(f"sector_png={sector_png}")
    print(f"json={json_path}")
    print(f"md={md_path}")
    return 0 if status in {"PASS", "WARN"} else 2


def summary_to_dict(summary: Any) -> dict[str, Any]:
    return {
        "nearest_distance_m": getattr(summary, "nearest_distance_m", None),
        "front_min_m": getattr(summary, "front_min_m", None),
        "left_min_m": getattr(summary, "left_min_m", None),
        "right_min_m": getattr(summary, "right_min_m", None),
        "rear_min_m": getattr(summary, "rear_min_m", None),
        "nearest_zone": getattr(summary, "nearest_zone", None),
        "coverage_ratio": getattr(summary, "coverage_ratio", None),
        "valid_points": getattr(summary, "valid_points", None),
    }


def evaluate(error: str, packets: int, points: int, summary: dict[str, Any]) -> tuple[str, list[str]]:
    if error:
        return "FAIL", [error]
    if packets <= 0 or points <= 0:
        return "FAIL", ["NO_LIDAR_PACKETS_OR_POINTS"]
    reasons = ["OK"]
    status = "PASS"
    if summary.get("nearest_distance_m") is None:
        status = "WARN"
        reasons = ["NO_VALID_NEAREST_DISTANCE"]
    return status, reasons


def draw_lidar_plot(path: Any, points: list[tuple[float, float, bool]], summary: dict[str, Any], angle_offset: float) -> None:
    if cv2 is None or np is None:
        path.write_bytes(b"")
        return
    size = 900
    img = np.zeros((size, size, 3), dtype=np.uint8)
    img[:] = (20, 11, 5)
    center = (size // 2, size // 2)
    max_m = 6.0
    for radius in (100, 200, 300, 400):
        cv2.circle(img, center, radius, (74, 50, 35), 1)
    for angle in range(0, 360, 30):
        rad = np.deg2rad(angle - 90)
        end = (int(center[0] + 410 * np.cos(rad)), int(center[1] + 410 * np.sin(rad)))
        cv2.line(img, center, end, (60, 44, 32), 1)
    for angle, dist, valid in points:
        if not valid or dist <= 0:
            continue
        rad = np.deg2rad(angle - 90)
        radius = min(410, int((dist / max_m) * 410))
        x = int(center[0] + radius * np.cos(rad))
        y = int(center[1] + radius * np.sin(rad))
        color = (34, 211, 238) if dist > 1.0 else (68, 68, 239)
        cv2.circle(img, (x, y), 2, color, -1)
    labels = {
        "FRONT": (center[0] - 52, 42),
        "LEFT": (30, center[1]),
        "RIGHT": (size - 135, center[1]),
        "BACK": (center[0] - 42, size - 34),
    }
    for label, pos in labels.items():
        cv2.putText(img, label, pos, cv2.FONT_HERSHEY_SIMPLEX, 0.8, (229, 242, 255), 2, cv2.LINE_AA)
    cv2.putText(img, f"angle_offset={angle_offset:+.1f} deg", (34, 56), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (148, 163, 184), 2, cv2.LINE_AA)
    y = 820
    for text in (
        f"nearest={fmt_m(summary.get('nearest_distance_m'))}",
        f"front={fmt_m(summary.get('front_min_m'))} left={fmt_m(summary.get('left_min_m'))}",
        f"right={fmt_m(summary.get('right_min_m'))} back={fmt_m(summary.get('rear_min_m'))}",
    ):
        cv2.putText(img, text, (34, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (229, 242, 255), 2, cv2.LINE_AA)
        y += 30
    cv2.imwrite(str(path), img)


def fmt_m(value: Any) -> str:
    try:
        return f"{float(value):.2f}m"
    except Exception:
        return "n/a"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Helmet LiDAR mount check")
    parser.add_argument("--seconds", type=float, default=15.0)
    parser.add_argument("--port", default=LIDAR_PORT)
    parser.add_argument("--baud", type=int, default=230400)
    parser.add_argument("--angle-offset-deg", type=float, default=0.0)
    parser.add_argument("--write-config", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(main())
