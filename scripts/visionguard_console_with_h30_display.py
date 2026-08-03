#!/usr/bin/env python3
"""VisionGuard status wrapper with optional H30 display-only pose output.

Stage F intentionally keeps H30 out of risk fusion and alert logic. By default it
never opens the H30 serial port; the display path is enabled only with
--enable-h30-display.
"""

from __future__ import annotations

import argparse
import math
import statistics
import sys
import time
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from visionguard.imu.h30_adapter import (  # noqa: E402
    DEFAULT_H30_YIS_BAUD,
    DEFAULT_H30_YIS_PORT,
    H30Pose,
    H30PoseAdapter,
    pose_from_frame,
)

H30_DISPLAY_ONLY = True
H30_FUSION_ENABLED = False
H30_ALERT_ENABLED = False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Display-only H30 pose wrapper for VisionGuard Stage F."
    )
    parser.add_argument("--seconds", type=float, default=5.0, help="Run duration in seconds; <=0 runs until Ctrl+C.")
    parser.add_argument("--enable-h30-display", action="store_true", help="Open H30 serial read-only and print pose fields.")
    parser.add_argument("--h30-port", default=DEFAULT_H30_YIS_PORT, help="H30 serial path or by-id path.")
    parser.add_argument("--h30-baud", type=int, default=DEFAULT_H30_YIS_BAUD, help="H30 serial baud rate.")
    parser.add_argument(
        "--h30-display-only",
        action="store_true",
        default=True,
        help="Kept true for Stage F; H30 remains display-only and never feeds fusion/alerts.",
    )
    return parser.parse_args()


def fmt(value: float | None, digits: int = 6) -> str:
    if value is None or not math.isfinite(float(value)):
        return "n/a"
    return f"{float(value):.{digits}f}"


def mean(values: Iterable[float | None]) -> float | None:
    clean = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if not clean:
        return None
    return statistics.fmean(clean)


def print_stage_flags() -> None:
    print(f"H30_DISPLAY_ONLY={H30_DISPLAY_ONLY}")
    print(f"H30_FUSION_ENABLED={H30_FUSION_ENABLED}")
    print(f"H30_ALERT_ENABLED={H30_ALERT_ENABLED}")


def run_disabled(seconds: float) -> int:
    print("VisionGuard Stage F wrapper")
    print_stage_flags()
    print("H30 display disabled")
    print("H30_ENABLED=False")
    print("H30_SERIAL_OPENED=False")
    start = time.monotonic()
    tick = 0
    try:
        while seconds <= 0 or time.monotonic() - start < seconds:
            tick += 1
            print(
                f"status_tick={tick} MAIN_FLOW_OK=True H30_ENABLED=False "
                "H30_DISPLAY=disabled H30_SERIAL_OPENED=False"
            )
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("INTERRUPTED_BY_USER=True")
    print(
        "SUMMARY main_flow_ok=True h30_enabled=False h30_opened=False "
        "h30_display_disabled=True"
    )
    return 0


def run_enabled(args: argparse.Namespace) -> int:
    print("VisionGuard Stage F wrapper")
    print_stage_flags()
    print("H30_ENABLED=True")
    print(f"H30_PORT={args.h30_port}")
    print(f"H30_BAUD={args.h30_baud}")
    print("H30_READ_ONLY=True")

    adapter = H30PoseAdapter(port=args.h30_port, baud=args.h30_baud, timeout=0.1)
    opened = False
    poses: list[H30Pose] = []
    invalid_frames = 0
    unavailable_count = 0
    start = time.monotonic()
    next_print = start

    try:
        try:
            adapter.open()
            opened = True
            time.sleep(0.5)
            adapter.reset_input_buffer()
            print("H30_SERIAL_OPENED=True")
        except Exception as exc:
            unavailable_count += 1
            print(f"H30_UNAVAILABLE reason=open_failed detail={exc}")
            print("H30_SERIAL_OPENED=False")

        while args.seconds <= 0 or time.monotonic() - start < args.seconds:
            if opened:
                try:
                    frames = adapter.reader.read_frames(1, timeout_s=0.6, chunk_size=67)
                except Exception as exc:
                    unavailable_count += 1
                    print(f"H30_UNAVAILABLE reason=read_failed detail={exc}")
                    opened = False
                    adapter.close()
                    time.sleep(1.0)
                    continue

                if not frames:
                    unavailable_count += 1
                    print("H30_UNAVAILABLE reason=no_frame")
                else:
                    pose = pose_from_frame(frames[-1])
                    poses.append(pose)
                    if not pose.valid:
                        invalid_frames += 1
                        print(
                            f"H30_INVALID_FRAME frame_id={pose.frame_id} "
                            f"checksum_ok={pose.checksum_ok} valid={pose.valid}"
                        )
                    if time.monotonic() >= next_print:
                        print(
                            f"H30 pitch_deg={fmt(pose.pitch_deg)} "
                            f"roll_deg={fmt(pose.roll_deg)} "
                            f"yaw_deg={fmt(pose.yaw_deg)} "
                            f"accel_norm={fmt(pose.accel_norm)} "
                            f"quat_norm={fmt(pose.quat_norm)} "
                            f"valid={pose.valid} "
                            f"H30_DISPLAY_ONLY={H30_DISPLAY_ONLY} "
                            f"H30_FUSION_ENABLED={H30_FUSION_ENABLED} "
                            f"H30_ALERT_ENABLED={H30_ALERT_ENABLED}"
                        )
                        next_print = time.monotonic() + 1.0
            else:
                print("H30_UNAVAILABLE reason=not_open main_flow_continues=True")
                time.sleep(1.0)
    except KeyboardInterrupt:
        print("INTERRUPTED_BY_USER=True")
    finally:
        adapter.close()

    frames_seen = len(poses)
    valid = [pose for pose in poses if pose.valid]
    valid_frames = len(valid)
    invalid_total = frames_seen - valid_frames
    valid_rate = (valid_frames / frames_seen) if frames_seen else 0.0
    print(
        "SUMMARY "
        f"main_flow_ok=True h30_enabled=True h30_opened={opened} "
        f"frames_seen={frames_seen} valid_frames={valid_frames} "
        f"invalid_frames={invalid_total} unavailable_count={unavailable_count} "
        f"valid_rate={valid_rate:.3f} "
        f"pitch_mean={fmt(mean(p.pitch_deg for p in valid))} "
        f"roll_mean={fmt(mean(p.roll_deg for p in valid))} "
        f"yaw_mean={fmt(mean(p.yaw_deg for p in valid))} "
        f"accel_norm_mean={fmt(mean(p.accel_norm for p in valid))} "
        f"quat_norm_mean={fmt(mean(p.quat_norm for p in valid))} "
        f"H30_DISPLAY_ONLY={H30_DISPLAY_ONLY} "
        f"H30_FUSION_ENABLED={H30_FUSION_ENABLED} "
        f"H30_ALERT_ENABLED={H30_ALERT_ENABLED}"
    )
    return 0


def main() -> int:
    args = parse_args()
    if not args.h30_display_only:
        print("WARNING h30_display_only_false_requested_but_stage_f_forces_display_only=True")
    if not args.enable_h30_display:
        return run_disabled(args.seconds)
    return run_enabled(args)


if __name__ == "__main__":
    raise SystemExit(main())
