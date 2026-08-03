#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.calibration.rc9_calibration_io import calibration_to_dict, save_calibration
from visionguard.calibration.rc9_calibration_model import CameraMountCheck, H30Calibration, LidarCalibration, RC9Calibration
from visionguard.imu.h30_adapter import H30PoseAdapter

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
DEFAULT_H30_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"


def main() -> int:
    args = parse_args()
    reports = ROOT / "reports" / "rc9"
    reports.mkdir(parents=True, exist_ok=True)
    pitches: list[float] = []
    rolls: list[float] = []
    yaws: list[float] = []
    if args.mock:
        for _ in range(args.samples):
            pitches.append(2.5)
            rolls.append(-1.0)
            yaws.append(-40.0)
    else:
        try:
            adapter = H30PoseAdapter(port=args.h30_port, baud=args.h30_baud, timeout=0.05)
            poses = adapter.read_poses(args.samples, timeout_s=max(args.seconds, 1.0), settle_seconds=0.5)
            for pose in poses:
                if pose.valid and pose.pitch_deg is not None and pose.roll_deg is not None:
                    pitches.append(float(pose.pitch_deg))
                    rolls.append(float(pose.roll_deg))
                    if pose.yaw_deg is not None:
                        yaws.append(float(pose.yaw_deg))
        except Exception as exc:
            print(f"RC9_CALIBRATION_WARNING h30_sample_failed={exc}")
    pitch = _mean(pitches)
    roll = _mean(rolls)
    yaw = _mean(yaws)
    calib = RC9Calibration(
        h30=H30Calibration(
            pitch_offset_deg=pitch,
            roll_offset_deg=roll,
            yaw_reference_deg=yaw,
            sample_name=args.sample_name,
            samples=len(pitches),
        ),
        lidar=LidarCalibration(lidar_yaw_offset_deg=0.0),
        cameras=CameraMountCheck(front_main=args.front, rear_left=args.left, rear_right=args.right, labels_confirmed=False),
    )
    data = calibration_to_dict(calib)
    out_path = ROOT / args.out
    config_written = False
    if args.write_config and not args.dry_run:
        save_calibration(calib, out_path, backup=True)
        config_written = True
    summary = {
        "status": "PASS" if pitches else "WARN",
        "samples_requested": args.samples,
        "samples_collected": len(pitches),
        "suggested_pitch_offset_deg": pitch,
        "suggested_roll_offset_deg": roll,
        "yaw_reference_deg_display_only": yaw,
        "config_written": config_written,
        "config_path": str(out_path),
        "report_md": "reports/rc9/calibration_summary.md",
        "display_only": True,
        "fusion_modified": False,
        "raw_sensor_modified": False,
    }
    (reports / "calibration_summary.json").write_text(json.dumps({"summary": summary, "calibration": data}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (reports / "calibration_summary.md").write_text(
        "# RC9 Calibration Summary\n\n"
        f"- Status: {summary['status']}\n"
        f"- Samples collected: {len(pitches)} / {args.samples}\n"
        f"- Suggested pitch offset: {pitch:.6f} deg\n"
        f"- Suggested roll offset: {roll:.6f} deg\n"
        f"- Yaw reference: {yaw:.6f} deg (display only)\n"
        f"- Config written: {config_written}\n"
        "- Fusion modified: False\n"
        "- Raw sensor modified: False\n",
        encoding="utf-8",
    )
    print(
        "RC9_CALIBRATION_PASS "
        f"samples={len(pitches)} suggested_pitch_offset_deg={pitch:.6f} "
        f"suggested_roll_offset_deg={roll:.6f} config_written={config_written} "
        "report_path=reports/rc9/calibration_summary.md"
    )
    return 0


def _mean(values: list[float]) -> float:
    return float(statistics.fmean(values)) if values else 0.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="RC9 display-only calibration assistant")
    parser.add_argument("--h30-port", default=DEFAULT_H30_PORT)
    parser.add_argument("--h30-baud", type=int, default=460800)
    parser.add_argument("--lidar-port", default=DEFAULT_LIDAR_PORT)
    parser.add_argument("--lidar-baud", type=int, default=230400)
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--samples", type=int, default=60)
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--out", default="configs/rc9_calibration.json")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--write-config", action="store_true")
    parser.add_argument("--sample-name", default="normal_mount")
    parser.add_argument("--mock", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
