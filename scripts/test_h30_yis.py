#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.imu.h30_yis import (
    DEFAULT_H30_YIS_BAUD,
    DEFAULT_H30_YIS_PORT,
    H30YisParser,
    H30YisSerialReader,
    build_mock_stream,
    format_vector,
)

LOGGER = logging.getLogger("test_h30_yis")


def main() -> int:
    parser = argparse.ArgumentParser(description="Independent H30 / Yesense YIS serial frame test. This script is read-only.")
    parser.add_argument("--mode", choices=("mock", "real"), default="mock")
    parser.add_argument("--port", default=DEFAULT_H30_YIS_PORT)
    parser.add_argument("--baud", type=int, default=DEFAULT_H30_YIS_BAUD)
    parser.add_argument("--frames", type=int, default=20)
    parser.add_argument("--timeout", type=float, default=3.0)
    parser.add_argument("--settle-seconds", type=float, default=0.5, help="Real mode: wait after open, reset input buffer, then collect")
    parser.add_argument("--raw", action="store_true", help="Print a hex preview for each parsed frame")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    print(
        f"H30 YIS test start mode={args.mode} port={args.port} baud={args.baud} "
        f"frames={args.frames} timeout={args.timeout}s settle_seconds={args.settle_seconds}s read_only=True"
    )

    if args.mode == "mock":
        frames, stats = _run_mock(args.frames)
        _print_frames(frames, args.raw)
        _print_summary(stats)
        return 0 if frames else 1

    frames, stats, error = _run_real(args.port, args.baud, args.frames, args.timeout, args.settle_seconds)
    if error:
        print(f"H30_SERIAL_ERROR {error}")
    _print_frames(frames, args.raw)
    _print_summary(stats)
    if not frames:
        print("H30_NO_YIS_FRAME_FOUND")
        print("possible causes: wrong port, wrong baud, disconnected, permission issue")
        return 1
    return 0


def _run_mock(frame_count: int):
    parser = H30YisParser()
    stream = build_mock_stream(frame_count)
    frames = parser.feed(stream)
    return frames[:frame_count], parser.stats


def _run_real(port: str, baud: int, frame_count: int, timeout_s: float, settle_seconds: float):
    reader = H30YisSerialReader(port=port, baud=baud, timeout=0.1)
    try:
        reader.open()
        settle = max(0.0, float(settle_seconds))
        if settle > 0:
            time.sleep(settle)
        reader.reset_input_buffer()
        start = time.monotonic()
        frames = reader.read_frames(max(1, frame_count), timeout_s=max(0.1, timeout_s), chunk_size=67)
        elapsed = time.monotonic() - start
        print(f"H30_REAL_READ elapsed_s={elapsed:.2f} bytes_seen={reader.parser.stats.bytes_seen} headers={reader.parser.stats.header_seen}")
        return frames, reader.parser.stats, ""
    except Exception as exc:
        return [], reader.parser.stats, str(exc)
    finally:
        reader.close()


def _print_frames(frames, raw: bool) -> None:
    for frame in frames:
        unknown = [f"0x{x:02X}" for x in frame.unknown_ids]
        valid_note = "valid" if frame.checksum_ok else "INVALID_CHECKSUM ignored_for_valid_stats"
        print(
            "frame "
            f"frame_id={frame.frame_id} "
            f"payload_len={frame.payload_len} "
            f"checksum_ok={frame.checksum_ok} "
            f"checksum_method={frame.checksum_method} "
            f"validity={valid_note} "
            f"accel={format_vector(frame.accel)} "
            f"gyro={format_vector(frame.gyro)} "
            f"euler_raw={format_vector(frame.euler_raw)} "
            f"quaternion={format_vector(frame.quaternion)} "
            f"unknown_ids={unknown}"
        )
        if not frame.checksum_ok:
            print("  warning=checksum failed; parsed fields are raw/debug only and excluded from valid stats")
        if frame.warnings:
            print("  warnings=" + ";".join(frame.warnings))
        if raw:
            print("  raw=" + frame.raw_preview(80))


def _print_summary(stats) -> None:
    print(
        "SUMMARY "
        f"bytes_seen={stats.bytes_seen} "
        f"headers_seen={stats.header_seen} "
        f"frames_seen={stats.frames_seen} "
        f"frames_parsed={stats.frames_parsed} "
        f"valid_frames={stats.valid_frames} "
        f"invalid_checksum_frames={stats.invalid_checksum_frames} "
        f"checksum_ok_count={stats.checksum_ok_count} "
        f"checksum_fail_count={stats.checksum_fail_count} "
        f"raw_accel_count={stats.raw_accel_count} "
        f"raw_gyro_count={stats.raw_gyro_count} "
        f"raw_euler_count={stats.raw_euler_count} "
        f"raw_quaternion_count={stats.raw_quaternion_count} "
        f"valid_accel_count={stats.valid_accel_count} "
        f"valid_gyro_count={stats.valid_gyro_count} "
        f"valid_euler_count={stats.valid_euler_count} "
        f"valid_quaternion_count={stats.valid_quaternion_count} "
        f"resync_drop_bytes={stats.resync_drop_bytes} "
        f"truncated_waits={stats.truncated_waits}"
    )


if __name__ == "__main__":
    raise SystemExit(main())
