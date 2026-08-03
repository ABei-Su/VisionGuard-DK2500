#!/usr/bin/env python3
"""Check RC12 helmet-mounted UI sensor visibility fields.

Display-layer validation only. This does not open devices, alter camera mapping,
modify LiDAR/H30/G60 parsers, enable alerts, or send voice commands.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from helmet_mount_common import (  # noqa: E402
    helmet_calibration_state,
    iso_now,
    load_helmet_mount_calibration,
    ts,
    write_json,
    write_md,
)

STATE_CANDIDATES = [
    ROOT / "reports" / "rc12" / "latest_state.json",
    ROOT / "reports" / "helmet_mount" / "rc12_helmet_smoke_latest.json",
]
OUT_DIR = ROOT / "reports" / "helmet_mount"


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
    except Exception:
        return None
    return None


def check(name: str, ok: bool, detail: str, warn_only: bool = False) -> dict[str, Any]:
    return {
        "name": name,
        "status": "PASS" if ok else ("WARN" if warn_only else "FAIL"),
        "detail": detail,
    }


def status_from(checks: list[dict[str, Any]]) -> str:
    statuses = [str(item.get("status")) for item in checks]
    if "FAIL" in statuses:
        return "FAIL"
    if "WARN" in statuses:
        return "WARN"
    return "PASS"


def main() -> int:
    state_path = next((p for p in STATE_CANDIDATES if p.exists()), None)
    state = read_json(state_path) if state_path else None
    calibration = load_helmet_mount_calibration()
    helmet_state = helmet_calibration_state(calibration)
    checks: list[dict[str, Any]] = []

    checks.append(check("state_file", state is not None, str(state_path) if state_path else "missing latest RC12 state"))
    state = state or {}

    cameras = state.get("cameras") or {}
    for key in ("front_main", "rear_left", "rear_right"):
        cam = cameras.get(key) or {}
        checks.append(check(f"camera_{key}", bool(cam), f"opened={cam.get('opened')} fps={cam.get('fps')}", warn_only=True))

    lidar = state.get("lidar") or {}
    lidar_has_sectors = any(k in lidar for k in ("front_mm", "left_mm", "right_mm", "back_mm"))
    checks.append(check("lidar_status", bool(lidar.get("status")), f"status={lidar.get('status')}"))
    checks.append(check("lidar_nearest", "nearest_mm" in lidar, f"nearest_mm={lidar.get('nearest_mm')}"))
    checks.append(check("lidar_sectors", lidar_has_sectors, f"front={lidar.get('front_mm')} left={lidar.get('left_mm')} right={lidar.get('right_mm')} back={lidar.get('back_mm')}", warn_only=True))

    h30 = state.get("h30") or {}
    checks.append(check("h30_status", bool(h30.get("status")), f"status={h30.get('status')}"))
    checks.append(check("h30_pose_values", all(k in h30 for k in ("pitch_deg", "roll_deg", "yaw_deg")), f"pitch={h30.get('pitch_deg')} roll={h30.get('roll_deg')} yaw={h30.get('yaw_deg')}"))
    checks.append(check("h30_yaw_display_only", bool((helmet_state.get("h30") or {}).get("yaw_display_only", True)), "yaw display only from helmet calibration"))

    g60 = state.get("g60") or state.get("gnss") or {}
    checks.append(check("g60_status", bool(g60.get("status")), f"status={g60.get('status')}"))
    no_fix_no_risk = bool(g60.get("no_fix_no_risk", True)) and bool((helmet_state.get("g60") or {}).get("indoor_no_fix_is_ok", True))
    checks.append(check("g60_no_fix_no_risk", no_fix_no_risk, f"fix_valid={g60.get('fix_valid')} indoor_no_fix_ok={(helmet_state.get('g60') or {}).get('indoor_no_fix_is_ok')}"))

    mapping = helmet_state.get("display_mapping") or {}
    checks.append(check("helmet_calibration_loaded", bool(helmet_state.get("loaded")), "configs/helmet_mount_calibration.json loaded"))
    checks.append(check("display_mapping_active", bool(mapping.get("active")), json.dumps(mapping.get("camera_panels", {}), ensure_ascii=False)))
    checks.append(check("rear_left_flip_horizontal", bool(((helmet_state.get("camera") or {}).get("rear_left") or {}).get("flip_horizontal")), "rear_left display-only flipH"))
    checks.append(check("h30_zero_calibrated", bool((helmet_state.get("h30") or {}).get("zero_calibrated")), "H30 mount zero calibration loaded"))
    checks.append(check("lidar_angle_offset", float((helmet_state.get("lidar") or {}).get("mount_angle_offset_deg") or 0.0) == 0.0, f"angle_offset={(helmet_state.get('lidar') or {}).get('mount_angle_offset_deg')}"))

    report = {
        "timestamp": iso_now(),
        "generated_by": "visionguard_rc12_ui_sensor_visibility_check.py",
        "status": status_from(checks),
        "state_path": str(state_path) if state_path else None,
        "checks": checks,
        "camera_display_mapping": mapping.get("camera_panels", {}),
        "helmet_calibration": helmet_state,
        "notes": [
            "This is a UI/Web visibility check only.",
            "Raw camera mapping, LiDAR driver, H30/G60 parsers, fusion, alerts, and Arduino/Nano are not modified.",
        ],
    }
    stamp = ts()
    json_path = OUT_DIR / f"ui_sensor_visibility_check_{stamp}.json"
    md_path = OUT_DIR / f"ui_sensor_visibility_check_{stamp}.md"
    write_json(json_path, report)
    write_md(md_path, "RC12 Helmet UI Sensor Visibility Check", report, [
        f"- json: `{json_path}`",
        "- scope: display-layer field visibility only",
    ])
    print(f"UI_SENSOR_VISIBILITY_{report['status']} json={json_path} md={md_path}")
    return 0 if report["status"] in {"PASS", "WARN"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
