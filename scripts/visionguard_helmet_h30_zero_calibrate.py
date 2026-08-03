#!/usr/bin/env python3
"""Suggest H30 helmet mount zero offsets from a still sample window."""

from __future__ import annotations

import argparse
import sys
from typing import Any

from helmet_mount_common import (
    CONFIG_PATH,
    H30_DIR,
    H30_PORT,
    LOG_DIR,
    load_config,
    mean,
    pstdev,
    save_config,
    iso_now,
    ts,
    write_json,
    write_log,
    write_md,
)


def main() -> int:
    args = parse_args()
    stamp = ts()
    H30_DIR.mkdir(parents=True, exist_ok=True)
    try:
        from visionguard.imu.h30_adapter import H30PoseAdapter

        adapter = H30PoseAdapter(port=args.port, baud=args.baud, timeout=0.1)
        frames = adapter.read_poses(frames=max(80, int(args.seconds * 80)), timeout_s=args.seconds + 3.0, settle_seconds=0.5)
        error = ""
    except Exception as exc:
        frames = []
        error = f"{type(exc).__name__}: {exc}"
    samples = len(frames)
    valid_frames = [f for f in frames if bool(getattr(f, "valid", False) and getattr(f, "checksum_ok", False))]
    valid_samples = len(valid_frames)
    valid_rate = valid_samples / max(samples, 1)
    pitch = values(valid_frames, "pitch_deg")
    roll = values(valid_frames, "roll_deg")
    yaw = values(valid_frames, "yaw_deg")
    accel_norm = [float(v) for f in valid_frames if (v := getattr(f, "accel_norm", None)) is not None]
    quat_norm = [float(v) for f in valid_frames if (v := getattr(f, "quat_norm", None)) is not None]
    stats = {
        "samples": samples,
        "valid_samples": valid_samples,
        "valid_rate": round(valid_rate, 4),
        "mean_pitch": rounded(mean(pitch)),
        "mean_roll": rounded(mean(roll)),
        "mean_yaw": rounded(mean(yaw)),
        "std_pitch": rounded(pstdev(pitch)),
        "std_roll": rounded(pstdev(roll)),
        "std_yaw": rounded(pstdev(yaw)),
        "accel_norm_mean": rounded(mean(accel_norm)),
        "accel_norm_std": rounded(pstdev(accel_norm)),
        "quat_norm_mean": rounded(mean(quat_norm)),
        "quat_norm_std": rounded(pstdev(quat_norm)),
    }
    suggested = {
        "mount_pitch_offset_deg": rounded(-stats["mean_pitch"]) if stats["mean_pitch"] is not None else None,
        "mount_roll_offset_deg": rounded(-stats["mean_roll"]) if stats["mean_roll"] is not None else None,
        "mount_yaw_offset_deg": rounded(-stats["mean_yaw"]) if stats["mean_yaw"] is not None else None,
        "yaw_display_only": True,
        "used_in_fusion": False,
    }
    status, reasons = evaluate(stats, error)
    config_backup = None
    config_written = False
    if args.write_config and status != "FAIL":
        config = load_config()
        h30 = config.setdefault("h30", {})
        h30.update(
            {
                "enabled": True,
                "port": args.port,
                "baud": args.baud,
                "mount_pitch_offset_deg": suggested["mount_pitch_offset_deg"],
                "mount_roll_offset_deg": suggested["mount_roll_offset_deg"],
                "mount_yaw_offset_deg": suggested["mount_yaw_offset_deg"],
                "yaw_display_only": True,
                "used_in_fusion": False,
                "zero_calibrated": True,
                "calibration_samples": valid_samples,
            }
        )
        config_backup = save_config(config)
        config_written = True
    data: dict[str, Any] = {
        "generated_by": "visionguard_helmet_h30_zero_calibrate.py",
        "timestamp": iso_now(),
        "status": status,
        "reasons": reasons,
        "port": args.port,
        "baud": args.baud,
        "seconds": args.seconds,
        "statistics": stats,
        "suggested_offsets": suggested,
        "config_path": str(CONFIG_PATH),
        "config_written": config_written,
        "config_backup": str(config_backup) if config_backup else None,
        "raw_h30_modified": False,
        "yaw_display_only": True,
        "h30_yaw_used_in_fusion": False,
        "notes": [
            "This is not magnetic calibration.",
            "Offsets are helmet display/context offsets only.",
            "Do not claim high precision attitude from this check alone.",
        ],
    }
    json_path = H30_DIR / f"h30_zero_{stamp}.json"
    md_path = H30_DIR / f"h30_zero_{stamp}.md"
    log_path = LOG_DIR / f"h30_zero_{stamp}.txt"
    write_json(json_path, data)
    write_log(log_path, data)
    write_md(
        md_path,
        "VisionGuard Helmet H30 Zero Calibration",
        data,
        [
            "",
            "## Operator Procedure",
            "",
            "- Put the helmet in the posture considered level and forward for normal wearing.",
            "- Keep it still for the sample window.",
            "- If `valid_rate` is low or pitch/roll std is high, rerun before writing config.",
            "- `mount_yaw_offset_deg` is display-only and must not enter fusion.",
        ],
    )
    print(f"HELMET_H30_ZERO_{status}")
    print(f"json={json_path}")
    print(f"md={md_path}")
    print(f"log={log_path}")
    return 0 if status in {"PASS", "WARN"} else 2


def values(frames: list[Any], attr: str) -> list[float]:
    out: list[float] = []
    for frame in frames:
        value = getattr(frame, attr, None)
        if value is not None:
            out.append(float(value))
    return out


def rounded(value: float | None) -> float | None:
    return round(float(value), 4) if value is not None else None


def evaluate(stats: dict[str, Any], error: str) -> tuple[str, list[str]]:
    reasons: list[str] = []
    if error:
        return "FAIL", [error]
    if stats["samples"] <= 0:
        return "FAIL", ["NO_H30_SAMPLES"]
    if stats["valid_rate"] < 0.8:
        return "FAIL", ["H30_VALID_RATE_TOO_LOW"]
    status = "PASS"
    if stats["valid_rate"] < 0.95:
        status = "WARN"
        reasons.append("H30_VALID_RATE_BELOW_0_95")
    if (stats["std_pitch"] is not None and stats["std_pitch"] > 2.0) or (stats["std_roll"] is not None and stats["std_roll"] > 2.0):
        status = "WARN"
        reasons.append("HELMET_NOT_STILL_ENOUGH_PITCH_ROLL_STD")
    if stats["std_yaw"] is not None and stats["std_yaw"] > 10.0:
        status = "WARN"
        reasons.append("YAW_UNSTABLE_DISPLAY_ONLY")
    return status, reasons or ["OK"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Helmet H30 zero calibration")
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--port", default=H30_PORT)
    parser.add_argument("--baud", type=int, default=460800)
    parser.add_argument("--write-config", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(main())
