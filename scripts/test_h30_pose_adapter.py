#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.imu.h30_adapter import DEFAULT_H30_YIS_BAUD, DEFAULT_H30_YIS_PORT, H30PoseAdapter, H30Pose


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only H30 pose adapter display test. Does not configure H30 or enter risk fusion.")
    parser.add_argument("--port", default=DEFAULT_H30_YIS_PORT)
    parser.add_argument("--baud", type=int, default=DEFAULT_H30_YIS_BAUD)
    parser.add_argument("--frames", type=int, default=120)
    parser.add_argument("--settle-seconds", type=float, default=0.5)
    parser.add_argument("--timeout", type=float, default=5.0)
    args = parser.parse_args()

    print(
        f"H30 pose adapter test start port={args.port} baud={args.baud} "
        f"frames={args.frames} settle_seconds={args.settle_seconds}s read_only=True fusion=OFF"
    )
    adapter = H30PoseAdapter(port=args.port, baud=args.baud, timeout=0.1)
    try:
        poses = adapter.read_poses(args.frames, timeout_s=args.timeout, settle_seconds=args.settle_seconds)
    except Exception as exc:
        print(f"H30_POSE_ADAPTER_ERROR {exc}")
        return 1

    for pose in poses:
        print(
            "pose "
            f"frame_id={pose.frame_id} "
            f"pitch_deg={_fmt(pose.pitch_deg)} "
            f"roll_deg={_fmt(pose.roll_deg)} "
            f"yaw_deg={_fmt(pose.yaw_deg)} "
            f"accel_norm={_fmt(pose.accel_norm)} "
            f"quat_norm={_fmt(pose.quat_norm)} "
            f"valid={pose.valid} "
            f"checksum_ok={pose.checksum_ok}"
        )
    _print_summary(poses)
    return 0 if any(p.valid for p in poses) else 1


def _print_summary(poses: list[H30Pose]) -> None:
    valid = [p for p in poses if p.valid]
    invalid = [p for p in poses if not p.valid]
    pitch = [p.pitch_deg for p in valid if p.pitch_deg is not None]
    roll = [p.roll_deg for p in valid if p.roll_deg is not None]
    yaw = [p.yaw_deg for p in valid if p.yaw_deg is not None]
    accel_norms = [p.accel_norm for p in valid if p.accel_norm is not None]
    quat_norms = [p.quat_norm for p in valid if p.quat_norm is not None]
    print(
        "SUMMARY "
        f"frames_seen={len(poses)} "
        f"valid_frames={len(valid)} "
        f"invalid_frames={len(invalid)} "
        f"pitch_mean={_fmt(_mean(pitch))} "
        f"pitch_min={_fmt(min(pitch) if pitch else None)} "
        f"pitch_max={_fmt(max(pitch) if pitch else None)} "
        f"roll_mean={_fmt(_mean(roll))} "
        f"roll_min={_fmt(min(roll) if roll else None)} "
        f"roll_max={_fmt(max(roll) if roll else None)} "
        f"yaw_mean={_fmt(_mean(yaw))} "
        f"yaw_min={_fmt(min(yaw) if yaw else None)} "
        f"yaw_max={_fmt(max(yaw) if yaw else None)} "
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
