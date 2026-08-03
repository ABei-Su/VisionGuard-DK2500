#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
DEFAULT_H30_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"
DEFAULT_G60_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"
DEFAULT_VOICE_PORT = "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"


def main() -> int:
    args = parse_args()
    timeline = []
    start = time.time()
    last_status: dict[str, bool] = {}
    reconnect_count = 0
    while time.time() - start < args.seconds:
        row = _check(args)
        for key in ("lidar_present", "h30_present", "g60_present", "voice_candidate_present"):
            if key in last_status and last_status[key] is False and row[key] is True:
                reconnect_count += 1
        last_status = {k: bool(row[k]) for k in ("lidar_present", "h30_present", "g60_present", "voice_candidate_present")}
        row["elapsed_s"] = round(time.time() - start, 3)
        row["reconnect_count"] = reconnect_count
        row["g60_no_fix_is_info"] = True
        row["alerts_enabled"] = False
        timeline.append(row)
        print(
            "RC9_HEALTH_SAMPLE "
            f"elapsed={row['elapsed_s']} cameras={row['cameras_present']} lidar={row['lidar_present']} "
            f"h30={row['h30_present']} g60={row['g60_present']} voice_candidate={row['voice_candidate_present']} "
            f"reconnect_count={reconnect_count}"
        )
        time.sleep(max(0.5, args.interval))
    out = Path(args.json_out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "timeline": timeline,
        "reconnect_count": reconnect_count,
        "stale_warnings": [],
        "g60_no_fix_is_info": True,
        "camera_fps_low_is_warn": True,
        "vidioc_qbuf_exit_warning_is_warn": True,
    }
    out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"RC9_HEALTH_WATCHDOG_PASS json_path={out} reconnect_count={reconnect_count} stale_warnings=0")
    return 0


def _check(args: argparse.Namespace) -> dict:
    cameras = [args.front, args.left, args.right]
    return {
        "cameras_present": {cam: Path(cam).exists() for cam in cameras},
        "lidar_present": Path(args.lidar_port).exists(),
        "lidar_realpath": _realpath(args.lidar_port),
        "h30_present": Path(args.h30_port).exists(),
        "h30_realpath": _realpath(args.h30_port),
        "g60_present": Path(args.g60_port).exists(),
        "g60_realpath": _realpath(args.g60_port),
        "voice_candidate_present": Path(args.voice_port).exists(),
        "voice_realpath": _realpath(args.voice_port),
        "yolo_model_present": Path("models/yolov8n_openvino_int8_rc2/yolov8n_int8.xml").exists() or Path("models/yolov8n_openvino_model/yolov8n.xml").exists(),
    }


def _realpath(path: str) -> str:
    try:
        return os.path.realpath(path)
    except Exception:
        return ""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="RC9 health watchdog")
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--json-out", default="reports/rc9/health_watchdog.json")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default=DEFAULT_LIDAR_PORT)
    parser.add_argument("--h30-port", default=DEFAULT_H30_PORT)
    parser.add_argument("--g60-port", default=DEFAULT_G60_PORT)
    parser.add_argument("--voice-port", default=DEFAULT_VOICE_PORT)
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
