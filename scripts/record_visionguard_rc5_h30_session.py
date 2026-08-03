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
from visionguard.fusion.h30_pose_risk import H30PoseRiskEvaluator
from visionguard.imu.h30_adapter import DEFAULT_H30_YIS_BAUD, DEFAULT_H30_YIS_PORT, H30PoseAdapter, pose_from_frame
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.lidar.types import LidarScan

LOGGER = logging.getLogger("record_visionguard_rc5_h30_session")
DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"


def main() -> int:
    parser = argparse.ArgumentParser(description="Record a lightweight RC5 H30/LiDAR session for offline review.")
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--out", default="")
    parser.add_argument("--h30-port", default=DEFAULT_H30_YIS_PORT)
    parser.add_argument("--h30-baud", type=int, default=DEFAULT_H30_YIS_BAUD)
    parser.add_argument("--lidar-port", default=DEFAULT_LIDAR_PORT)
    parser.add_argument("--lidar-baud", type=int, default=230400)
    parser.add_argument("--hz", type=float, default=20.0)
    parser.add_argument("--enable-h30", action="store_true")
    parser.add_argument("--enable-lidar-summary", action="store_true")
    parser.add_argument("--yolo-summary-off", action="store_true", default=True)
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    try:
        setup_logging(load_config())
    except Exception:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", force=True)

    out = Path(args.out) if args.out else ROOT / "recordings" / "h30_rc5" / f"rc5_session_{time.strftime('%Y%m%d_%H%M%S')}.csv"
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)

    h30 = None
    lidar = None
    evaluator = H30PoseRiskEvaluator()
    h30_frames = 0
    h30_valid = 0
    h30_invalid = 0
    lidar_packets_start = 0
    lidar_points_start = 0
    last_summary = None

    try:
        if args.enable_h30:
            h30 = H30PoseAdapter(args.h30_port, args.h30_baud, timeout=0.01)
            h30.open()
            time.sleep(0.2)
            h30.reset_input_buffer()
            LOGGER.info("H30 recorder opened read_only=True port=%s baud=%d", args.h30_port, args.h30_baud)
        if args.enable_lidar_summary:
            lidar = TMiniPlusLidar(port=args.lidar_port, baud=args.lidar_baud, mode="real", timeout=0.02, scenario="clear_room", smoothing_alpha=None, history_size=1)
            lidar.open()
            lidar_packets_start = lidar.packets_received
            lidar_points_start = lidar.points_received
            LOGGER.info("LiDAR recorder opened port=%s baud=%d", args.lidar_port, args.lidar_baud)

        fields = [
            "timestamp_ns", "timestamp_s", "h30_valid", "h30_pitch_deg", "h30_roll_deg", "h30_yaw_deg",
            "h30_accel_norm", "h30_quat_norm", "h30_pose_status", "h30_pose_score", "h30_pose_reason",
            "lidar_nearest_mm", "lidar_front_mm", "lidar_left_mm", "lidar_right_mm", "lidar_back_mm",
            "lidar_packets", "lidar_points",
        ]
        samples_written = 0
        interval = 1.0 / max(1e-6, float(args.hz))
        deadline = time.monotonic() + max(0.0, float(args.seconds))
        with out.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            while time.monotonic() < deadline:
                start = time.monotonic()
                pose = None
                risk = None
                if h30 is not None:
                    frames = h30.reader.read_frames(1, timeout_s=0.02, chunk_size=67)
                    if frames:
                        pose = pose_from_frame(frames[-1])
                        h30_frames += 1
                        if pose.valid:
                            h30_valid += 1
                        else:
                            h30_invalid += 1
                        risk = evaluator.evaluate(
                            pitch_deg=pose.pitch_deg,
                            roll_deg=pose.roll_deg,
                            yaw_deg=pose.yaw_deg,
                            valid=pose.valid,
                            accel_norm=pose.accel_norm,
                            quat_norm=pose.quat_norm,
                            timestamp_s=pose.timestamp,
                            fusion_allowed=False,
                            alert_allowed=False,
                        )
                if lidar is not None:
                    scan = lidar.read_scan()
                    if scan.points:
                        last_summary = lidar.summarize_scan(LidarScan(time.time(), scan.points, source="rc5_session", mode="real", angle_offset_deg=lidar.angle_offset_deg))
                row = {
                    "timestamp_ns": int(time.time() * 1_000_000_000),
                    "timestamp_s": f"{time.time():.6f}",
                    "h30_valid": pose.valid if pose else False,
                    "h30_pitch_deg": _val(pose.pitch_deg if pose else None),
                    "h30_roll_deg": _val(pose.roll_deg if pose else None),
                    "h30_yaw_deg": _val(pose.yaw_deg if pose else None),
                    "h30_accel_norm": _val(pose.accel_norm if pose else None),
                    "h30_quat_norm": _val(pose.quat_norm if pose else None),
                    "h30_pose_status": risk.h30_pose_status if risk else "NOT_COMPUTED",
                    "h30_pose_score": _val(risk.h30_pose_score if risk else None),
                    "h30_pose_reason": risk.h30_pose_reason if risk else "",
                    "lidar_nearest_mm": _mm(last_summary.nearest_distance_m if last_summary else None),
                    "lidar_front_mm": _mm(last_summary.front_min_m if last_summary else None),
                    "lidar_left_mm": _mm(last_summary.left_min_m if last_summary else None),
                    "lidar_right_mm": _mm(last_summary.right_min_m if last_summary else None),
                    "lidar_back_mm": _mm(last_summary.rear_min_m if last_summary else None),
                    "lidar_packets": 0 if lidar is None else lidar.packets_received - lidar_packets_start,
                    "lidar_points": 0 if lidar is None else lidar.points_received - lidar_points_start,
                }
                writer.writerow(row)
                samples_written += 1
                sleep_s = interval - (time.monotonic() - start)
                if sleep_s > 0:
                    time.sleep(sleep_s)
    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    except Exception as exc:
        LOGGER.error("RC5 session recorder failed: %s", exc)
        return 1
    finally:
        if h30 is not None:
            h30.close()
        if lidar is not None:
            lidar.close()

    h30_valid_rate = h30_valid / h30_frames if h30_frames else 0.0
    lidar_packets = 0 if lidar is None else lidar.packets_received - lidar_packets_start
    lidar_points = 0 if lidar is None else lidar.points_received - lidar_points_start
    LOGGER.info(
        "RC5 session recorder complete: samples_written=%d h30_frames=%d h30_valid_rate=%.3f h30_invalid=%d lidar_packets=%d lidar_points=%d output=%s",
        samples_written, h30_frames, h30_valid_rate, h30_invalid, lidar_packets, lidar_points, out,
    )
    return 0


def _val(value: Any) -> str:
    if value is None:
        return ""
    try:
        return f"{float(value):.6f}"
    except Exception:
        return str(value)


def _mm(value_m: float | None) -> str:
    return "n/a" if value_m is None else str(int(round(value_m * 1000.0)))


if __name__ == "__main__":
    raise SystemExit(main())
