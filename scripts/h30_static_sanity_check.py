#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.imu.h30_yis import DEFAULT_H30_YIS_BAUD, DEFAULT_H30_YIS_PORT, H30YisFrame, H30YisSerialReader


def main() -> int:
    parser = argparse.ArgumentParser(description="Static sanity check for H30 / Yesense frames. Read-only; valid stats use checksum_ok frames only.")
    parser.add_argument("--port", default=DEFAULT_H30_YIS_PORT)
    parser.add_argument("--baud", type=int, default=DEFAULT_H30_YIS_BAUD)
    parser.add_argument("--frames", type=int, default=300)
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--settle-seconds", type=float, default=0.5)
    args = parser.parse_args()

    frames, stats, elapsed, error = collect_frames(args.port, args.baud, args.frames, args.timeout, args.settle_seconds)
    valid = [f for f in frames if f.checksum_ok]
    if error:
        print(f"H30_STATIC_ERROR {error}")
    print(f"frames_seen={stats.frames_seen}")
    print(f"valid_frames={len(valid)}")
    print(f"checksum_fail_count={stats.checksum_fail_count}")
    print(f"parse_rate_hz={len(valid) / max(1e-6, elapsed):.3f}")
    _print_vec_stats("accel", [f.accel for f in valid if f.accel is not None])
    accel_norms = [_norm(f.accel) for f in valid if f.accel is not None]
    print(f"accel_norm_mean={_mean(accel_norms):.6f}")
    print(f"accel_norm_std={_std(accel_norms):.6f}")
    gyros = [f.gyro for f in valid if f.gyro is not None]
    _print_vec_stats("gyro", gyros)
    print(f"gyro_abs_mean_xyz={_fmt_vec(_vec_mean([tuple(abs(x) for x in v) for v in gyros]))}")
    print(f"gyro_abs_max_xyz={_fmt_vec(_vec_max([tuple(abs(x) for x in v) for v in gyros]))}")
    eulers = [f.euler_raw for f in valid if f.euler_raw is not None]
    print(f"euler_mean_raw={_fmt_vec(_vec_mean(eulers))}")
    print(f"euler_min_raw={_fmt_vec(_vec_min(eulers))}")
    print(f"euler_max_raw={_fmt_vec(_vec_max(eulers))}")
    quats = [f.quaternion for f in valid if f.quaternion is not None]
    print(f"quat_mean={_fmt_vec(_vec_mean(quats))}")
    quat_norms = [_norm(q) for q in quats]
    print(f"quat_norm_mean={_mean(quat_norms):.6f}")
    print(f"quat_norm_std={_std(quat_norms):.6f}")
    return 0 if valid else 1


def collect_frames(port: str, baud: int, frames: int, timeout_s: float, settle_s: float):
    reader = H30YisSerialReader(port=port, baud=baud, timeout=0.1)
    try:
        reader.open()
        if settle_s > 0:
            time.sleep(settle_s)
        reader.reset_input_buffer()
        start = time.monotonic()
        parsed = reader.read_frames(max(1, frames), timeout_s=max(0.1, timeout_s), chunk_size=67)
        elapsed = time.monotonic() - start
        return parsed, reader.parser.stats, elapsed, ""
    except Exception as exc:
        return [], reader.parser.stats, 0.0, str(exc)
    finally:
        reader.close()


def _print_vec_stats(name: str, values: list[tuple[float, ...]]) -> None:
    print(f"{name}_mean_xyz={_fmt_vec(_vec_mean(values))}")


def _norm(value: tuple[float, ...] | None) -> float:
    if value is None:
        return 0.0
    return math.sqrt(sum(float(x) * float(x) for x in value))


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _std(values: list[float]) -> float:
    if not values:
        return 0.0
    mu = _mean(values)
    return math.sqrt(sum((x - mu) ** 2 for x in values) / len(values))


def _vec_mean(values: list[tuple[float, ...]]) -> tuple[float, ...]:
    if not values:
        return ()
    width = len(values[0])
    return tuple(sum(v[i] for v in values) / len(values) for i in range(width))


def _vec_min(values: list[tuple[float, ...]]) -> tuple[float, ...]:
    if not values:
        return ()
    width = len(values[0])
    return tuple(min(v[i] for v in values) for i in range(width))


def _vec_max(values: list[tuple[float, ...]]) -> tuple[float, ...]:
    if not values:
        return ()
    width = len(values[0])
    return tuple(max(v[i] for v in values) for i in range(width))


def _fmt_vec(value: tuple[float, ...]) -> str:
    return "(" + ", ".join(f"{x:.6f}" for x in value) + ")" if value else "n/a"


if __name__ == "__main__":
    raise SystemExit(main())
