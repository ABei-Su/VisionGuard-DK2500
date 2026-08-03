#!/usr/bin/env python3
"""Record RC6 H30/G60/LiDAR summaries for field tests.

This recorder is read-only for H30 and G60. It does not perform risk fusion and
does not send configuration commands.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import logging
import sys
import time
from collections import deque
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.gnss.g60_adapter import DEFAULT_G60_BAUD, DEFAULT_G60_PORT, G60Adapter, G60State
from visionguard.imu.h30_adapter import DEFAULT_H30_YIS_BAUD, DEFAULT_H30_YIS_PORT, H30Pose, H30PoseAdapter, pose_from_frame
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.lidar.types import LidarPoint

BASE_HUD_PATH = ROOT / "scripts" / "visionguard_hud_threecam_lidar.py"
DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
DEFAULT_LIDAR_BAUD = 230400
LOGGER = logging.getLogger("record_visionguard_rc6_session")


def main() -> int:
    parser = argparse.ArgumentParser(description="Record RC6 H30/G60/LiDAR session CSV.")
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--hz", type=float, default=20.0)
    parser.add_argument("--out", default="")
    parser.add_argument("--record-dir", default="recordings/rc6")
    parser.add_argument("--enable-h30", action="store_true")
    parser.add_argument("--enable-g60", action="store_true")
    parser.add_argument("--enable-lidar-summary", action="store_true")
    parser.add_argument("--enable-yolo-summary", action="store_true")
    parser.add_argument("--h30-port", default=DEFAULT_H30_YIS_PORT)
    parser.add_argument("--h30-baud", type=int, default=DEFAULT_H30_YIS_BAUD)
    parser.add_argument("--g60-port", default=DEFAULT_G60_PORT)
    parser.add_argument("--g60-baud", type=int, default=DEFAULT_G60_BAUD)
    parser.add_argument("--lidar-port", default=DEFAULT_LIDAR_PORT)
    parser.add_argument("--lidar-baud", type=int, default=DEFAULT_LIDAR_BAUD)
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", force=True)
    base_hud = _load_base_hud()
    output_path = _output_path(args)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    h30_adapter: H30PoseAdapter | None = None
    g60_adapter: G60Adapter | None = None
    lidar_runtime: Any | None = None
    point_history: deque[tuple[float, LidarPoint]] = deque(maxlen=20000)

    h30_frames = 0
    h30_valid = 0
    g60_fix_valid_seen = False
    g60_state: G60State | None = None
    h30_pose: H30Pose | None = None
    samples_written = 0

    try:
        if args.enable_h30:
            h30_adapter = H30PoseAdapter(port=args.h30_port, baud=args.h30_baud, timeout=0.01)
            h30_adapter.open()
            time.sleep(0.2)
            h30_adapter.reset_input_buffer()
            LOGGER.info("H30 enabled read_only=True port=%s baud=%d", args.h30_port, args.h30_baud)
        if args.enable_g60:
            g60_adapter = G60Adapter(port=args.g60_port, baud=args.g60_baud, timeout=0.05)
            g60_adapter.open()
            LOGGER.info("G60 enabled read_only=True port=%s baud=%d", args.g60_port, args.g60_baud)
        if args.enable_lidar_summary:
            lidar_runtime = base_hud.LidarRuntime(
                lidar=TMiniPlusLidar(
                    port=args.lidar_port,
                    baud=args.lidar_baud,
                    mode="real",
                    timeout=0.02,
                    scenario="clear_room",
                    angle_offset_deg=0.0,
                    max_distance_m=12.0,
                    smoothing_alpha=None,
                    history_size=1,
                )
            )
            base_hud._try_open_lidar(lidar_runtime, time.monotonic())
            LOGGER.info("LiDAR summary enabled port=%s baud=%d", args.lidar_port, args.lidar_baud)

        with output_path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=_fields())
            writer.writeheader()
            start_s = time.monotonic()
            next_sample_s = start_s
            period_s = 1.0 / max(0.1, args.hz)
            while True:
                now_s = time.monotonic()
                if args.seconds > 0 and now_s - start_s >= args.seconds:
                    break
                if now_s < next_sample_s:
                    time.sleep(min(0.02, next_sample_s - now_s))
                    continue
                next_sample_s += period_s

                if h30_adapter is not None:
                    try:
                        frames = h30_adapter.reader.read_frames(1, timeout_s=0.02, chunk_size=67)
                        if frames:
                            h30_pose = pose_from_frame(frames[-1])
                            h30_frames += 1
                            if h30_pose.valid:
                                h30_valid += 1
                    except Exception as exc:
                        LOGGER.warning("H30 read failed; continuing: %s", exc)
                if g60_adapter is not None:
                    try:
                        g60_state = g60_adapter.read_state(max_lines=16)
                        g60_fix_valid_seen = g60_fix_valid_seen or bool(g60_state.fix_valid)
                    except Exception as exc:
                        LOGGER.warning("G60 read failed; continuing: %s", exc)
                summary = None
                if lidar_runtime is not None:
                    base_hud._read_lidar(lidar_runtime, point_history, 250.0, now_s)
                    base_hud._prune_points(point_history, now_s)
                    summary = base_hud._summarize_points(lidar_runtime.lidar, point_history, 0.0)

                writer.writerow(_row(h30_pose, g60_state, summary, lidar_runtime, args))
                samples_written += 1
    finally:
        if h30_adapter is not None:
            h30_adapter.close()
        if g60_adapter is not None:
            g60_adapter.close()
        if lidar_runtime is not None:
            try:
                lidar_runtime.lidar.close()
            except Exception:
                pass

    h30_valid_rate = h30_valid / h30_frames if h30_frames else 0.0
    lidar_packets = lidar_runtime.lidar.packets_received if lidar_runtime is not None else 0
    lidar_points = lidar_runtime.lidar.points_received if lidar_runtime is not None else 0
    LOGGER.info(
        "samples_written=%d h30_enabled=%s h30_valid_rate=%.3f g60_enabled=%s g60_fix_valid_seen=%s "
        "g60_latest_fix_valid=%s g60_latest_num_satellites=%s g60_latest_satellites_in_view=%s "
        "g60_latest_antenna_status=%s lidar_packets=%d lidar_points=%d output_path=%s",
        samples_written,
        args.enable_h30,
        h30_valid_rate,
        args.enable_g60,
        g60_fix_valid_seen,
        bool(g60_state.fix_valid) if g60_state is not None else False,
        _value(g60_state.num_satellites if g60_state is not None else None),
        _value(g60_state.satellites_in_view if g60_state is not None else None),
        _value(g60_state.antenna_status if g60_state is not None else None),
        lidar_packets,
        lidar_points,
        output_path,
    )
    return 0


def _load_base_hud() -> Any:
    spec = importlib.util.spec_from_file_location("visionguard_base_hud", BASE_HUD_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to import base HUD script: {BASE_HUD_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _output_path(args: argparse.Namespace) -> Path:
    if args.out:
        path = Path(args.out)
        return path if path.is_absolute() else ROOT / path
    record_dir = Path(args.record_dir)
    if not record_dir.is_absolute():
        record_dir = ROOT / record_dir
    return record_dir / f"rc6_session_{time.strftime('%Y%m%d_%H%M%S')}.csv"


def _fields() -> list[str]:
    return [
        "timestamp_ns", "timestamp_s",
        "h30_enabled", "h30_valid", "h30_pitch_deg", "h30_roll_deg", "h30_yaw_deg", "h30_accel_norm", "h30_quat_norm",
        "g60_enabled", "g60_status", "g60_fix_valid", "g60_fix_quality", "g60_rmc_status", "g60_latitude_deg", "g60_longitude_deg",
        "g60_speed_mps", "g60_course_deg", "g60_num_satellites", "g60_satellites_in_view", "g60_hdop", "g60_antenna_status",
        "lidar_nearest_mm", "lidar_front_mm", "lidar_left_mm", "lidar_right_mm", "lidar_back_mm", "lidar_packets", "lidar_points",
    ]


def _row(pose: H30Pose | None, state: G60State | None, summary: Any, lidar_runtime: Any, args: argparse.Namespace) -> dict[str, Any]:
    now = time.time()
    return {
        "timestamp_ns": int(now * 1_000_000_000),
        "timestamp_s": f"{now:.6f}",
        "h30_enabled": args.enable_h30,
        "h30_valid": bool(pose.valid) if pose else False,
        "h30_pitch_deg": _num(pose.pitch_deg if pose else None),
        "h30_roll_deg": _num(pose.roll_deg if pose else None),
        "h30_yaw_deg": _num(pose.yaw_deg if pose else None),
        "h30_accel_norm": _num(pose.accel_norm if pose else None),
        "h30_quat_norm": _num(pose.quat_norm if pose else None),
        "g60_enabled": args.enable_g60,
        "g60_status": state.status_text if state else "",
        "g60_fix_valid": bool(state.fix_valid) if state else False,
        "g60_fix_quality": _value(state.fix_quality if state else None),
        "g60_rmc_status": _value(state.rmc_status if state else None),
        "g60_latitude_deg": _num(state.latitude_deg if state else None),
        "g60_longitude_deg": _num(state.longitude_deg if state else None),
        "g60_speed_mps": _num(state.speed_mps if state else None),
        "g60_course_deg": _num(state.course_deg if state else None),
        "g60_num_satellites": _value(state.num_satellites if state else None),
        "g60_satellites_in_view": _value(state.satellites_in_view if state else None),
        "g60_hdop": _num(state.hdop if state else None),
        "g60_antenna_status": _value(state.antenna_status if state else None),
        "lidar_nearest_mm": _mm(summary.nearest_distance_m if summary else None),
        "lidar_front_mm": _mm(summary.front_min_m if summary else None),
        "lidar_left_mm": _mm(summary.left_min_m if summary else None),
        "lidar_right_mm": _mm(summary.right_min_m if summary else None),
        "lidar_back_mm": _mm(summary.rear_min_m if summary else None),
        "lidar_packets": lidar_runtime.lidar.packets_received if lidar_runtime is not None else 0,
        "lidar_points": lidar_runtime.lidar.points_received if lidar_runtime is not None else 0,
    }


def _num(value: Any) -> str:
    if value is None:
        return ""
    try:
        return f"{float(value):.6f}"
    except Exception:
        return str(value)


def _value(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _mm(value_m: float | None) -> str:
    if value_m is None:
        return ""
    return f"{value_m * 1000.0:.0f}"


if __name__ == "__main__":
    raise SystemExit(main())
