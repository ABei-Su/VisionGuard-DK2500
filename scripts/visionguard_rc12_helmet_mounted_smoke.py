#!/usr/bin/env python3
"""RC12 helmet-mounted smoke test.

This script reuses the existing RC8 async pipeline for a bounded headless run.
It does not modify RC12 code, sensor adapters, fusion rules, alerts, Arduino/
Nano hardware, or the AI voice module.
"""

from __future__ import annotations

import argparse
import sys
import time
import urllib.request
from types import SimpleNamespace
from typing import Any

from helmet_mount_common import (
    CAMERA_MAP,
    CONFIG_PATH,
    G60_PORT,
    H30_PORT,
    LIDAR_PORT,
    LOG_DIR,
    REPORT_DIR,
    load_config,
    iso_now,
    status_from_checks,
    ts,
    write_json,
    write_log,
    write_md,
)


def main() -> int:
    args = parse_args()
    stamp = ts()
    config = load_config()
    calibration = calibration_summary(config)
    snap: dict[str, Any] = {}
    error = ""
    try:
        from visionguard.runtime.rc8_async_pipeline import RC8Pipeline

        pipeline = RC8Pipeline(pipeline_args(args, config))
        pipeline.start()
        end = time.monotonic() + args.seconds
        while time.monotonic() < end:
            snap = pipeline.snapshot()
            time.sleep(args.interval)
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        try:
            pipeline.stop()  # type: ignore[name-defined]
        except Exception:
            pass
    checks = build_checks(snap, error)
    status = status_from_checks(checks)
    api_state = web_api_probe(args.web_state_url)
    data = {
        "generated_by": "visionguard_rc12_helmet_mounted_smoke.py",
        "timestamp": iso_now(),
        "status": status,
        "seconds": args.seconds,
        "config_path": str(CONFIG_PATH),
        "calibration_loaded": calibration,
        "checks": checks,
        "snapshot_summary": snapshot_summary(snap),
        "web_api_state_probe": api_state,
        "alerts_enabled": False,
        "arduino_nano_control": False,
        "stm32_control": False,
        "voice_commands_sent": False,
        "core_runtime_modified": False,
        "lidar_driver_modified": False,
        "camera_mapping_changed": False,
    }
    json_path = REPORT_DIR / f"rc12_helmet_smoke_{stamp}.json"
    md_path = REPORT_DIR / f"rc12_helmet_smoke_{stamp}.md"
    log_path = LOG_DIR / f"rc12_helmet_smoke_{stamp}.txt"
    write_json(json_path, data)
    write_log(log_path, data)
    write_md(
        md_path,
        "VisionGuard RC12 Helmet Mounted Smoke",
        data,
        [
            "",
            "## Calibration Loaded",
            "",
            f"- camera display transform loaded: `{calibration['camera_display_transform_loaded']}`",
            f"- H30 mount offsets loaded: `{calibration['h30_mount_offsets_loaded']}`",
            f"- LiDAR angle offset loaded: `{calibration['lidar_angle_offset_loaded']}`",
            f"- G60 no-fix no-risk loaded: `{calibration['g60_no_fix_no_risk_loaded']}`",
            "",
            "## Safety Boundary",
            "",
            "- Alerts are off.",
            "- Arduino/Nano/STM32 are not controlled.",
            "- AI voice commands are not sent.",
            "- H30 yaw and G60 course remain display-only.",
        ],
    )
    print(f"RC12_HELMET_MOUNTED_SMOKE_{status}")
    print(f"json={json_path}")
    print(f"md={md_path}")
    print(f"log={log_path}")
    return 0 if status in {"PASS", "WARN"} else 2


def pipeline_args(args: argparse.Namespace, config: dict[str, Any]) -> SimpleNamespace:
    h30 = config.get("h30", {})
    lidar = config.get("lidar", {})
    g60 = config.get("g60", {})
    return SimpleNamespace(
        front=CAMERA_MAP["front_main"],
        left=CAMERA_MAP["rear_left"],
        right=CAMERA_MAP["rear_right"],
        enable_cameras=True,
        enable_lidar=True,
        lidar_port=lidar.get("port", LIDAR_PORT),
        lidar_baud=int(lidar.get("baud", 230400)),
        enable_h30_ui=True,
        enable_h30_record=False,
        enable_h30_shadow_risk=False,
        enable_h30_fusion=False,
        h30_port=h30.get("port", H30_PORT),
        h30_baud=int(h30.get("baud", 460800)),
        h30_warn_deg=25.0,
        h30_danger_deg=45.0,
        h30_debounce_seconds=0.5,
        enable_g60_ui=True,
        enable_g60_record=False,
        enable_g60_shadow_context=False,
        enable_g60_fusion=False,
        g60_port=g60.get("port", G60_PORT),
        g60_baud=int(g60.get("baud", 9600)),
        g60_stale_seconds=3.0,
        g60_min_satellites=4,
        g60_max_hdop=4.0,
        yolo_mode=args.yolo_mode,
        yolo_device=args.yolo_device,
        yolo_model=args.yolo_model,
        yolo_cameras="front",
        yolo_every_n=3,
        yolo_target_fps=5.0,
        prefer_int8=args.prefer_int8,
        class_profile="safety",
        det_thres=0.35,
    )


def calibration_summary(config: dict[str, Any]) -> dict[str, Any]:
    camera = config.get("camera", {})
    h30 = config.get("h30", {})
    lidar = config.get("lidar", {})
    g60 = config.get("g60", {})
    return {
        "config_exists": CONFIG_PATH.exists(),
        "camera_display_transform_loaded": bool(camera),
        "camera_transforms": {
            role: {
                "rotate_deg": item.get("rotate_deg", 0),
                "flip_horizontal": item.get("flip_horizontal", False),
                "flip_vertical": item.get("flip_vertical", False),
                "verified_by_human": item.get("verified_by_human", False),
            }
            for role, item in camera.items()
        },
        "h30_mount_offsets_loaded": bool(h30),
        "h30_offsets": {
            "pitch": h30.get("mount_pitch_offset_deg", 0.0),
            "roll": h30.get("mount_roll_offset_deg", 0.0),
            "yaw_display_only": h30.get("yaw_display_only", True),
            "used_in_fusion": h30.get("used_in_fusion", False),
            "zero_calibrated": h30.get("zero_calibrated", False),
        },
        "lidar_angle_offset_loaded": bool(lidar),
        "lidar_angle_offset_deg": lidar.get("mount_angle_offset_deg", 0.0),
        "g60_no_fix_no_risk_loaded": bool(g60.get("indoor_no_fix_is_ok", True)) and not bool(g60.get("used_for_risk_when_no_fix", False)),
    }


def build_checks(snap: dict[str, Any], error: str) -> list[dict[str, Any]]:
    if error:
        return [{"name": "pipeline_start", "status": "FAIL", "error": error}]
    checks: list[dict[str, Any]] = [{"name": "pipeline_start", "status": "PASS"}]
    cameras = snap.get("cameras", {}) or {}
    for role in ("front_main", "rear_left", "rear_right"):
        item = cameras.get(role, {}) or {}
        frames = int(item.get("frames_seen") or 0)
        checks.append(
            {
                "name": f"camera_{role}",
                "status": "PASS" if frames > 0 and item.get("opened") else "FAIL",
                "frames_seen": frames,
                "fps": item.get("fps"),
                "age_ms": item.get("age_ms"),
                "error": item.get("error", ""),
            }
        )
    lidar = snap.get("lidar", {}) or {}
    checks.append(
        {
            "name": "lidar",
            "status": "PASS" if int(lidar.get("lidar_packets") or 0) > 0 and int(lidar.get("lidar_points") or 0) > 0 else "FAIL",
            "packets": lidar.get("lidar_packets", 0),
            "points": lidar.get("lidar_points", 0),
            "nearest_mm": lidar.get("nearest_mm"),
            "error": lidar.get("error", ""),
        }
    )
    h30 = snap.get("h30", {}) or {}
    valid_rate = float(h30.get("valid_rate") or 0.0)
    checks.append(
        {
            "name": "h30",
            "status": "PASS" if h30.get("opened") and valid_rate >= 0.8 else "WARN" if h30.get("opened") else "FAIL",
            "valid_rate": valid_rate,
            "frames_seen": h30.get("frames_seen", 0),
            "yaw_display_only": True,
            "fusion_enabled": bool(h30.get("fusion_enabled", False)),
            "error": h30.get("error", ""),
        }
    )
    g60 = snap.get("g60", {}) or {}
    g60_status = str(g60.get("status_text", "G60_UNAVAILABLE"))
    checks.append(
        {
            "name": "g60",
            "status": "PASS" if g60_status in {"G60_NO_FIX", "G60_FIX", "G60_WAITING"} or g60.get("opened") else "WARN",
            "status_text": g60_status,
            "fix_valid": bool(g60.get("fix_valid", False)),
            "no_fix_no_risk": True,
            "course_display_only": True,
            "fusion_enabled": bool(g60.get("fusion_enabled", False)),
            "error": g60.get("error", ""),
        }
    )
    yolo = snap.get("yolo", {}) or {}
    checks.append(
        {
            "name": "yolo",
            "status": "PASS" if yolo.get("real_available") or str(yolo.get("mode")) in {"off", "mock"} else "WARN",
            "mode": yolo.get("mode"),
            "real_available": bool(yolo.get("real_available")),
            "selected_device": yolo.get("selected_device"),
            "fps": yolo.get("fps"),
            "latency_ms": yolo.get("latency_ms"),
            "error": yolo.get("error", ""),
        }
    )
    return checks


def snapshot_summary(snap: dict[str, Any]) -> dict[str, Any]:
    return {
        "cameras": {
            role: {
                "opened": item.get("opened"),
                "frames_seen": item.get("frames_seen"),
                "fps": item.get("fps"),
                "age_ms": item.get("age_ms"),
                "device": item.get("device"),
            }
            for role, item in (snap.get("cameras", {}) or {}).items()
        },
        "lidar": {
            key: (snap.get("lidar", {}) or {}).get(key)
            for key in ("opened", "status", "nearest_mm", "front_mm", "left_mm", "right_mm", "back_mm", "lidar_packets", "lidar_points", "age_ms")
        },
        "h30": {
            "opened": (snap.get("h30", {}) or {}).get("opened"),
            "valid_rate": (snap.get("h30", {}) or {}).get("valid_rate"),
            "pose_status": (snap.get("h30", {}) or {}).get("pose_status"),
            "yaw_display_only": True,
        },
        "g60": {
            "opened": (snap.get("g60", {}) or {}).get("opened"),
            "status_text": (snap.get("g60", {}) or {}).get("status_text"),
            "fix_valid": (snap.get("g60", {}) or {}).get("fix_valid"),
            "no_fix_no_risk": True,
        },
        "yolo": {
            "mode": (snap.get("yolo", {}) or {}).get("mode"),
            "real_available": (snap.get("yolo", {}) or {}).get("real_available"),
            "selected_device": (snap.get("yolo", {}) or {}).get("selected_device"),
            "fps": (snap.get("yolo", {}) or {}).get("fps"),
            "latency_ms": (snap.get("yolo", {}) or {}).get("latency_ms"),
        },
    }


def web_api_probe(url: str) -> dict[str, Any]:
    try:
        with urllib.request.urlopen(url, timeout=1.0) as resp:
            payload = resp.read(512)
            return {"url": url, "status": "PASS", "http_status": resp.status, "bytes": len(payload)}
    except Exception as exc:
        return {"url": url, "status": "WARN", "error": f"{type(exc).__name__}: {exc}", "note": "RC12 web server is optional for this smoke test."}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="RC12 helmet-mounted smoke test")
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--yolo-mode", choices=("off", "real", "mock"), default="real")
    parser.add_argument("--yolo-device", choices=("AUTO", "NPU", "CPU"), default="AUTO")
    parser.add_argument("--yolo-model", default="")
    parser.add_argument("--prefer-int8", action="store_true")
    parser.add_argument("--web-state-url", default="http://127.0.0.1:8016/api/state")
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(main())
