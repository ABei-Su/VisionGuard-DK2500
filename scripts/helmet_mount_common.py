#!/usr/bin/env python3
"""Shared helpers for VisionGuard helmet-mount validation scripts.

This module is intentionally script-local. It does not change RC12 runtime,
sensor adapters, risk fusion, alerts, Arduino/Nano control, or AI voice output.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import socket
import statistics
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

CONFIG_PATH = ROOT / "configs" / "helmet_mount_calibration.json"
LOG_DIR = ROOT / "logs" / "helmet_mount"
REPORT_DIR = ROOT / "reports" / "helmet_mount"
CAMERA_DIR = REPORT_DIR / "camera_check"
LIDAR_DIR = REPORT_DIR / "lidar_check"
H30_DIR = REPORT_DIR / "h30_check"
G60_DIR = REPORT_DIR / "g60_check"

CAMERA_MAP = {
    "front_main": "/dev/video0",
    "rear_left": "/dev/video2",
    "rear_right": "/dev/video4",
}
LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
H30_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"
G60_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"
VOICE_PORT = "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"


def ts() -> str:
    return time.strftime("%Y%m%d_%H%M%S")


def iso_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def ensure_dirs() -> None:
    for path in (
        ROOT / "configs",
        LOG_DIR,
        REPORT_DIR,
        CAMERA_DIR,
        LIDAR_DIR,
        H30_DIR,
        G60_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)


def default_calibration() -> dict[str, Any]:
    return {
        "version": "helmet_mount_calibration_v1",
        "created_at": None,
        "camera": {
            "front_main": {
                "device": "/dev/video0",
                "role": "front_main",
                "rotate_deg": 0,
                "flip_horizontal": False,
                "flip_vertical": False,
                "verified_by_human": False,
                "note": "Do not change device mapping. Only use display transform if needed.",
            },
            "rear_left": {
                "device": "/dev/video2",
                "role": "rear_left",
                "rotate_deg": 0,
                "flip_horizontal": False,
                "flip_vertical": False,
                "verified_by_human": False,
                "note": "Left/right must be confirmed from real image, not USB port order.",
            },
            "rear_right": {
                "device": "/dev/video4",
                "role": "rear_right",
                "rotate_deg": 0,
                "flip_horizontal": False,
                "flip_vertical": False,
                "note": "Left/right must be confirmed from real image, not USB port order.",
                "verified_by_human": False,
            },
        },
        "h30": {
            "enabled": True,
            "port": H30_PORT,
            "baud": 460800,
            "mount_pitch_offset_deg": 0.0,
            "mount_roll_offset_deg": 0.0,
            "mount_yaw_offset_deg": 0.0,
            "yaw_display_only": True,
            "used_in_fusion": False,
            "zero_calibrated": False,
            "calibration_samples": 0,
            "note": "Helmet mounting may be tilted. Apply offsets only for display/context, not for claiming high precision attitude.",
        },
        "lidar": {
            "enabled": True,
            "port": LIDAR_PORT,
            "baud": 230400,
            "mount_angle_offset_deg": 0.0,
            "front_sector_center_deg": 0.0,
            "left_sector_center_deg": 90.0,
            "right_sector_center_deg": -90.0,
            "back_sector_center_deg": 180.0,
            "sector_width_deg": 60.0,
            "zero_calibrated": False,
            "note": "LiDAR sector mapping may need angle offset after helmet mounting.",
        },
        "g60": {
            "enabled": True,
            "port": G60_PORT,
            "baud": 9600,
            "indoor_no_fix_is_ok": True,
            "course_display_only": True,
            "used_for_risk_when_no_fix": False,
        },
        "camera_current_binding": {
            "enabled": False,
            "source": "default_calibration",
            "front_main_device": "/dev/video0",
            "rear_left_device": "/dev/video2",
            "rear_right_device": "/dev/video4",
            "verified_by_human": False,
            "note": "Display/runtime input hint only. Raw adapter code is unchanged.",
        },
        "display_mapping": {
            "enabled": True,
            "note": "Display-only mapping for helmet-mounted UI. Raw device mapping is unchanged.",
            "camera_panels": {
                "front_main": "rear_right",
                "rear_left": "rear_left",
                "rear_right": "front_main",
            },
        },
        "voice": {
            "read_only": True,
            "protocol_confirmed": False,
            "commands_sent": False,
            "control_enabled": False,
        },
        "arduino_nano_alarm": {
            "managed_by_this_pack": False,
            "dk2500_control_loop_completed": False,
            "note": "Nano/Arduino alarm module is independent and must not be modified by Intel-side validation.",
        },
    }


def ensure_config() -> dict[str, Any]:
    ensure_dirs()
    if CONFIG_PATH.exists():
        return load_config()
    data = default_calibration()
    data["created_at"] = iso_now()
    CONFIG_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return data


def load_config() -> dict[str, Any]:
    ensure_dirs()
    if not CONFIG_PATH.exists():
        return ensure_config()
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return default_calibration()




def load_helmet_mount_calibration(path: str | Path = CONFIG_PATH) -> dict[str, Any]:
    """Load helmet display calibration with safe fallback.

    Missing or malformed calibration must never crash UI/Web rendering.
    """
    try:
        p = Path(path)
        if not p.is_absolute():
            p = ROOT / p
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else default_calibration()
    except Exception:
        pass
    return default_calibration()


def helmet_calibration_state(calibration: dict[str, Any]) -> dict[str, Any]:
    camera = calibration.get("camera", {}) or {}
    h30 = calibration.get("h30", {}) or {}
    lidar = calibration.get("lidar", {}) or {}
    g60 = calibration.get("g60", {}) or {}
    voice = calibration.get("voice", {}) or {}
    alarm = calibration.get("arduino_nano_alarm", {}) or {}
    camera_current_binding = calibration.get("camera_current_binding", {}) or {}
    display_mapping = calibration.get("display_mapping", {}) or {}
    camera_panels = display_mapping.get("camera_panels", {}) or {}
    return {
        "loaded": bool(calibration),
        "camera_current_binding": {
            "enabled": bool(camera_current_binding.get("enabled", False)),
            "source": camera_current_binding.get("source", ""),
            "front_main_device": camera_current_binding.get("front_main_device", (camera.get("front_main") or {}).get("device")),
            "rear_left_device": camera_current_binding.get("rear_left_device", (camera.get("rear_left") or {}).get("device")),
            "rear_right_device": camera_current_binding.get("rear_right_device", (camera.get("rear_right") or {}).get("device")),
            "verified_by_human": bool(camera_current_binding.get("verified_by_human", False)),
            "note": camera_current_binding.get("note", ""),
        },
        "camera": {
            role: {
                "device": item.get("device"),
                "verified_by_human": bool(item.get("verified_by_human", False)),
                "rotate_deg": int(item.get("rotate_deg") or 0),
                "flip_horizontal": bool(item.get("flip_horizontal", False)),
                "flip_vertical": bool(item.get("flip_vertical", False)),
            }
            for role, item in camera.items()
        },
        "display_mapping": {
            "enabled": bool(display_mapping.get("enabled", False)),
            "camera_panels": {
                "front_main": str(camera_panels.get("front_main", "front_main")),
                "rear_left": str(camera_panels.get("rear_left", "rear_left")),
                "rear_right": str(camera_panels.get("rear_right", "rear_right")),
            },
            "active": bool(display_mapping.get("enabled", False)) and any(
                str(camera_panels.get(role, role)) != role for role in ("front_main", "rear_left", "rear_right")
            ),
        },
        "h30": {
            "zero_calibrated": bool(h30.get("zero_calibrated", False)),
            "mount_pitch_offset_deg": h30.get("mount_pitch_offset_deg", 0.0),
            "mount_roll_offset_deg": h30.get("mount_roll_offset_deg", 0.0),
            "mount_yaw_offset_deg": h30.get("mount_yaw_offset_deg", 0.0),
            "yaw_display_only": bool(h30.get("yaw_display_only", True)),
            "used_in_fusion": bool(h30.get("used_in_fusion", False)),
        },
        "lidar": {
            "mount_angle_offset_deg": lidar.get("mount_angle_offset_deg", 0.0),
            "zero_calibrated": bool(lidar.get("zero_calibrated", False)),
            "open_field_validation_claimed": False,
        },
        "g60": {
            "indoor_no_fix_is_ok": bool(g60.get("indoor_no_fix_is_ok", True)),
            "course_display_only": bool(g60.get("course_display_only", True)),
            "used_for_risk_when_no_fix": bool(g60.get("used_for_risk_when_no_fix", False)),
        },
        "voice": {
            "read_only": bool(voice.get("read_only", True)),
            "protocol_confirmed": bool(voice.get("protocol_confirmed", False)),
            "commands_sent": bool(voice.get("commands_sent", False)),
            "control_enabled": bool(voice.get("control_enabled", False)),
        },
        "arduino_nano_alarm": {
            "managed_by_this_pack": bool(alarm.get("managed_by_this_pack", False)),
            "dk2500_control_loop_completed": bool(alarm.get("dk2500_control_loop_completed", False)),
        },
    }


def resolve_camera_display_role(panel_role: str, calibration: dict[str, Any]) -> str:
    """Resolve display panel role to source camera role without changing capture.

    Example: panel front_main can display source rear_right for helmet-mounted UI.
    Missing config falls back to identity mapping.
    """
    try:
        mapping = ((calibration.get("display_mapping", {}) or {}).get("camera_panels", {}) or {})
        if not bool((calibration.get("display_mapping", {}) or {}).get("enabled", False)):
            return panel_role
        source = str(mapping.get(panel_role, panel_role))
        if source in {"front_main", "rear_left", "rear_right"}:
            return source
    except Exception:
        pass
    return panel_role


def apply_camera_binding_to_args(args: Any, calibration: dict[str, Any]) -> None:
    """Apply helmet camera binding to RC12 wrapper args only.

    This is a runtime input hint for existing RC12 wrappers. It does not modify
    camera adapter code, dataset capture, raw acquisition logic, or device-role
    truth claims. Missing/disabled binding leaves args unchanged.
    """
    try:
        binding = calibration.get("camera_current_binding", {}) or {}
        if not bool(binding.get("enabled", False)):
            return
        front = binding.get("front_main_device")
        left = binding.get("rear_left_device")
        right = binding.get("rear_right_device")
        if front:
            setattr(args, "front", str(front))
        if left:
            setattr(args, "left", str(left))
        if right:
            setattr(args, "right", str(right))
    except Exception:
        return


def apply_camera_display_transform(frame: Any, camera_role: str, calibration: dict[str, Any]) -> Any:
    """Apply display-only camera transform.

    This does not change capture device mapping, raw acquisition, dataset
    capture, sensor adapters, or fusion. On any error, return the original frame.
    """
    if frame is None:
        return frame
    try:
        import cv2  # type: ignore

        item = ((calibration.get("camera", {}) or {}).get(camera_role, {}) or {})
        out = frame
        rotate = int(item.get("rotate_deg") or 0)
        if rotate == 90:
            out = cv2.rotate(out, cv2.ROTATE_90_CLOCKWISE)
        elif rotate == 180:
            out = cv2.rotate(out, cv2.ROTATE_180)
        elif rotate == 270:
            out = cv2.rotate(out, cv2.ROTATE_90_COUNTERCLOCKWISE)
        if bool(item.get("flip_horizontal", False)):
            out = cv2.flip(out, 1)
        if bool(item.get("flip_vertical", False)):
            out = cv2.flip(out, 0)
        return out
    except Exception:
        return frame

def backup_config() -> Path | None:
    if not CONFIG_PATH.exists():
        return None
    backup = CONFIG_PATH.with_name(CONFIG_PATH.name + f".bak.{ts()}")
    shutil.copy2(CONFIG_PATH, backup)
    return backup


def save_config(data: dict[str, Any]) -> Path | None:
    ensure_dirs()
    backup = backup_config()
    CONFIG_PATH.write_text(json.dumps(jsonable(data), indent=2, ensure_ascii=False), encoding="utf-8")
    return backup


def jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        if isinstance(value, float) and not math.isfinite(value):
            return None
        return value
    if isinstance(value, Path):
        return str(value)
    return str(value)


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(jsonable(data), indent=2, ensure_ascii=False), encoding="utf-8")


def write_log(path: Path, data: dict[str, Any]) -> None:
    lines = [
        f"status={data.get('status')}",
        f"timestamp={data.get('timestamp')}",
        f"generated_by={data.get('generated_by')}",
    ]
    for key, value in data.items():
        if key in {"status", "timestamp", "generated_by"}:
            continue
        lines.append(f"{key}={json.dumps(jsonable(value), ensure_ascii=False)}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_md(path: Path, title: str, data: dict[str, Any], extra_lines: list[str] | None = None) -> None:
    lines = [f"# {title}", "", f"- generated_at: `{data.get('timestamp', iso_now())}`", f"- status: `{data.get('status', 'UNKNOWN')}`"]
    if extra_lines:
        lines.extend(["", *extra_lines])
    lines.extend(["", "## Summary", ""])
    for key, value in data.items():
        if key in {"raw_frames", "raw_lines"}:
            continue
        lines.append(f"- `{key}`: `{_short(value)}`")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _short(value: Any) -> str:
    text = json.dumps(jsonable(value), ensure_ascii=False)
    return text if len(text) < 600 else text[:597] + "..."


def status_from_checks(checks: list[dict[str, Any]]) -> str:
    statuses = [str(item.get("status", "UNKNOWN")).upper() for item in checks]
    if any(s == "FAIL" for s in statuses):
        return "FAIL"
    if any(s == "WARN" for s in statuses):
        return "WARN"
    if statuses and all(s in {"PASS", "INFO"} for s in statuses):
        return "PASS"
    return "WARN"


def path_check(path: str | Path, required: bool = True) -> dict[str, Any]:
    p = Path(path)
    exists = p.exists()
    return {
        "path": str(p),
        "exists": exists,
        "status": "PASS" if exists else ("FAIL" if required else "WARN"),
    }


def hostname() -> str:
    try:
        return socket.gethostname()
    except Exception:
        return "unknown"


def mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def pstdev(values: list[float]) -> float | None:
    return statistics.pstdev(values) if len(values) > 1 else 0.0 if values else None


def newest(pattern: str) -> Path | None:
    items = sorted(ROOT.glob(pattern), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
    return items[0] if items else None


def read_json_file(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def import_ok(module_name: str) -> tuple[bool, str]:
    try:
        __import__(module_name)
        return True, ""
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def realpath_text(path: str | Path) -> str | None:
    p = Path(path)
    if not p.exists():
        return None
    try:
        return os.path.realpath(str(p))
    except Exception:
        return str(p)
