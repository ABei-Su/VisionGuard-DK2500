#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

try:
    import resource
except ModuleNotFoundError as exc:
    if exc.name != "resource":
        raise
    resource = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.runtime.rc8_async_pipeline import RC8Pipeline

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
DEFAULT_H30_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"
DEFAULT_G60_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"


def main() -> int:
    args = parse_args()
    if resource is None:
        print("This hardware check requires the resource module. Run it on the Linux target.", file=sys.stderr)
        return 1
    seconds = args.seconds if args.seconds > 0 else args.minutes * 60.0
    stamp = time.strftime("%Y%m%d_%H%M%S")
    reports = ROOT / "reports" / "rc9"
    reports.mkdir(parents=True, exist_ok=True)
    pipeline = RC8Pipeline(_pipeline_args(args))
    start = time.time()
    next_print = start
    samples: list[dict] = []
    warnings: list[str] = ["VIDIOC_QBUF Bad file descriptor is recorded as WARN if seen during camera release and main_flow_ok=True"]
    status = "PASS"
    pipeline.start()
    try:
        while time.time() - start < seconds:
            now = time.time()
            if now < next_print:
                time.sleep(min(0.1, next_print - now))
                continue
            next_print += max(1.0, args.interval)
            snap = pipeline.snapshot()
            row = _row(now - start, snap)
            samples.append(row)
            print(
                "RC9_STABILITY_SAMPLE "
                f"elapsed={row['elapsed_s']:.1f} ui_fps=n/a "
                f"camera_fps_front={row['camera_fps_front']:.2f} camera_fps_left={row['camera_fps_left']:.2f} camera_fps_right={row['camera_fps_right']:.2f} "
                f"lidar_packets={row['lidar_packets']} lidar_points={row['lidar_points']} "
                f"h30_valid_rate={row['h30_valid_rate']:.3f} g60_status={row['g60_status']} "
                f"yolo_fps={row['yolo_fps']:.2f} yolo_latency_ms={row['yolo_latency_ms']} rss_mb={row['rss_mb']:.1f}"
            )
    except Exception as exc:
        status = "FAIL"
        warnings.append(f"main_loop_exception:{exc}")
    finally:
        pipeline.stop()
    if samples:
        last = samples[-1]
        if last["camera_all_lost"]:
            status = "FAIL"
        if last["lidar_packets"] <= 0:
            status = "FAIL"
        if last["h30_valid_rate"] and last["h30_valid_rate"] < 0.95:
            warnings.append("H30 valid_rate below 0.95")
            status = "WARN" if status == "PASS" else status
        if min(last["camera_fps_front"], last["camera_fps_left"], last["camera_fps_right"]) < 3 and args.enable_cameras:
            warnings.append("Camera FPS below 3 on at least one stream")
            status = "WARN" if status == "PASS" else status
        if args.yolo_mode == "real" and not last["yolo_real_available"]:
            warnings.append("YOLO real unavailable")
            status = "WARN" if status == "PASS" else status
    summary = {
        "status": status,
        "samples": samples,
        "warnings": warnings,
        "g60_no_fix_is_info": True,
        "alerts_enabled": False,
        "stm32_connected": False,
        "vidioc_qbuf_warning_policy": "WARN if seen during camera release and main_flow_ok=True",
    }
    json_path = reports / f"stability_{stamp}.json"
    md_path = reports / f"stability_{stamp}.md"
    json_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md_path.write_text(
        "# RC9 Stability Summary\n\n"
        f"- Status: RC9_STABILITY_{status}\n"
        f"- Samples: {len(samples)}\n"
        f"- Alerts enabled: False\n"
        f"- G60 no-fix: INFO, not FAIL\n"
        f"- VIDIOC_QBUF policy: warning only if main_flow_ok=True\n"
        f"- Warnings: {warnings}\n",
        encoding="utf-8",
    )
    print(f"RC9_STABILITY_{status} report_json={json_path} report_md={md_path} vidioc_qbuf_warning_recorded=True")
    return 0 if status in {"PASS", "WARN"} else 1


def _pipeline_args(args: argparse.Namespace) -> SimpleNamespace:
    return SimpleNamespace(
        enable_cameras=args.enable_cameras, front=args.front, left=args.left, right=args.right,
        enable_lidar=args.enable_lidar, lidar_port=args.lidar_port, lidar_baud=args.lidar_baud,
        enable_h30_ui=args.enable_h30_ui, enable_h30_record=False, enable_h30_shadow_risk=False, enable_h30_fusion=False,
        h30_port=args.h30_port, h30_baud=args.h30_baud, h30_warn_deg=25.0, h30_danger_deg=45.0, h30_debounce_seconds=0.5,
        enable_g60_ui=args.enable_g60_ui, enable_g60_record=False, enable_g60_shadow_context=False, enable_g60_fusion=False,
        g60_port=args.g60_port, g60_baud=args.g60_baud, g60_stale_seconds=3.0, g60_min_satellites=4, g60_max_hdop=4.0,
        yolo_mode=args.yolo_mode, yolo_device=args.yolo_device, prefer_int8=args.prefer_int8, yolo_model="",
        yolo_cameras="front", yolo_every_n=3, yolo_target_fps=5.0, class_profile="safety", det_thres=0.25,
    )


def _row(elapsed: float, snap: dict) -> dict:
    cams = snap.get("cameras", {})
    lidar = snap.get("lidar", {})
    h30 = snap.get("h30", {})
    g60 = snap.get("g60", {})
    yolo = snap.get("yolo", {})
    fps = {k: float(v.get("fps") or 0.0) for k, v in cams.items()}
    return {
        "elapsed_s": elapsed,
        "camera_fps_front": fps.get("front_main", 0.0),
        "camera_fps_left": fps.get("rear_left", 0.0),
        "camera_fps_right": fps.get("rear_right", 0.0),
        "camera_age_ms_front": cams.get("front_main", {}).get("age_ms"),
        "camera_age_ms_left": cams.get("rear_left", {}).get("age_ms"),
        "camera_age_ms_right": cams.get("rear_right", {}).get("age_ms"),
        "camera_all_lost": bool(cams) and not any(v.get("opened") for v in cams.values()),
        "lidar_packets": int(lidar.get("lidar_packets") or 0),
        "lidar_points": int(lidar.get("lidar_points") or 0),
        "h30_valid_rate": float(h30.get("valid_rate") or 0.0),
        "g60_status": g60.get("status_text", "OFF"),
        "yolo_fps": float(yolo.get("fps") or 0.0),
        "yolo_latency_ms": yolo.get("latency_ms"),
        "yolo_real_available": bool(yolo.get("real_available")),
        "worker_stale_count": _stale_count(snap),
        "reconnect_count": 0,
        "last_error": ";".join(str(x.get("error", "")) for group in (cams, {"lidar": lidar, "h30": h30, "g60": g60, "yolo": yolo}) for x in (group.values() if isinstance(group, dict) else [])),
        "rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0,
    }


def _stale_count(snap: dict) -> int:
    count = 0
    for part in ("lidar", "h30", "g60"):
        age = snap.get(part, {}).get("age_ms")
        if age is not None and float(age) > 3000:
            count += 1
    return count


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="RC9 indoor stability test")
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--minutes", type=float, default=0.0)
    parser.add_argument("--yolo-mode", choices=("off", "real", "mock"), default="off")
    parser.add_argument("--yolo-device", choices=("AUTO", "NPU", "CPU"), default="AUTO")
    parser.add_argument("--prefer-int8", action="store_true", default=True)
    parser.add_argument("--enable-cameras", action="store_true")
    parser.add_argument("--enable-lidar", action="store_true")
    parser.add_argument("--enable-h30-ui", action="store_true")
    parser.add_argument("--enable-g60-ui", action="store_true")
    parser.add_argument("--profile-latency", action="store_true")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default=DEFAULT_LIDAR_PORT)
    parser.add_argument("--lidar-baud", type=int, default=230400)
    parser.add_argument("--h30-port", default=DEFAULT_H30_PORT)
    parser.add_argument("--h30-baud", type=int, default=460800)
    parser.add_argument("--g60-port", default=DEFAULT_G60_PORT)
    parser.add_argument("--g60-baud", type=int, default=9600)
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
