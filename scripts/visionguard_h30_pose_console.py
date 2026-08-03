#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.imu.h30_adapter import DEFAULT_H30_YIS_BAUD, DEFAULT_H30_YIS_PORT, H30Pose, H30PoseAdapter, pose_from_frame


def main() -> int:
    parser = argparse.ArgumentParser(description="Display-only H30 pose console. Read-only, no fusion, no alert.")
    parser.add_argument("--port", default=DEFAULT_H30_YIS_PORT)
    parser.add_argument("--baud", type=int, default=DEFAULT_H30_YIS_BAUD)
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--hz", type=float, default=5.0)
    parser.add_argument("--settle-seconds", type=float, default=0.5)
    args = parser.parse_args()

    print("H30_DISPLAY_ONLY=True")
    print("H30_FUSION_ENABLED=False")
    print("H30_ALERT_ENABLED=False")
    print(
        f"H30 pose console start port={args.port} baud={args.baud} "
        f"seconds={args.seconds} hz={args.hz} settle_seconds={args.settle_seconds} read_only=True"
    )

    adapter = H30PoseAdapter(port=args.port, baud=args.baud, timeout=0.1)
    poses: list[H30Pose] = []
    invalid_empty = 0
    try:
        adapter.open()
        if args.settle_seconds > 0:
            time.sleep(args.settle_seconds)
        adapter.reset_input_buffer()
        start = time.monotonic()
        interval = 1.0 / max(0.1, args.hz)
        next_tick = start
        while time.monotonic() - start < max(0.0, args.seconds):
            now = time.monotonic()
            if now < next_tick:
                time.sleep(min(0.02, next_tick - now))
                continue
            frames = adapter.reader.read_frames(1, timeout_s=min(0.2, interval), chunk_size=67)
            if not frames:
                invalid_empty += 1
                print(f"timestamp={time.time():.3f} H30_INVALID_FRAME valid=False reason=no_frame")
            else:
                pose = pose_from_frame(frames[-1])
                poses.append(pose)
                if not pose.valid:
                    print(
                        f"timestamp={pose.timestamp:.3f} H30_INVALID_FRAME valid=False "
                        f"checksum_ok={pose.checksum_ok} frame_id={pose.frame_id}"
                    )
                else:
                    print(
                        f"timestamp={pose.timestamp:.3f} valid=True "
                        f"pitch_deg={_fmt(pose.pitch_deg)} "
                        f"roll_deg={_fmt(pose.roll_deg)} "
                        f"yaw_deg={_fmt(pose.yaw_deg)} "
                        f"accel_norm={_fmt(pose.accel_norm)} "
                        f"quat_norm={_fmt(pose.quat_norm)}"
                    )
            next_tick += interval
    except Exception as exc:
        print(f"H30_POSE_CONSOLE_ERROR {exc}")
        return 1
    finally:
        adapter.close()

    _print_summary(poses, invalid_empty)
    return 0 if any(p.valid for p in poses) else 1


def _print_summary(poses: list[H30Pose], invalid_empty: int) -> None:
    valid = [p for p in poses if p.valid]
    invalid_frames = len([p for p in poses if not p.valid]) + invalid_empty
    frames_seen = len(poses) + invalid_empty
    pitch = [p.pitch_deg for p in valid if p.pitch_deg is not None]
    roll = [p.roll_deg for p in valid if p.roll_deg is not None]
    yaw = [p.yaw_deg for p in valid if p.yaw_deg is not None]
    accel_norms = [p.accel_norm for p in valid if p.accel_norm is not None]
    quat_norms = [p.quat_norm for p in valid if p.quat_norm is not None]
    valid_rate = len(valid) / frames_seen if frames_seen else 0.0
    print(
        "SUMMARY "
        f"frames_seen={frames_seen} "
        f"valid_frames={len(valid)} "
        f"invalid_frames={invalid_frames} "
        f"valid_rate={valid_rate:.6f} "
        f"pitch_mean={_fmt(_mean(pitch))} "
        f"roll_mean={_fmt(_mean(roll))} "
        f"yaw_mean={_fmt(_mean(yaw))} "
        f"accel_norm_mean={_fmt(_mean(accel_norms))} "
        f"quat_norm_mean={_fmt(_mean(quat_norms))}"
    )


def _mean(values: list[float | None]) -> float | None:
    clean = [float(v) for v in values if v is not None]
    if not clean:
        return None
    return sum(clean) / len(clean)


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{float(value):.6f}"


if __name__ == "__main__":
    raise SystemExit(main())
