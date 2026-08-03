#!/usr/bin/env python3
"""Build the combined helmet-mount validation report."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from helmet_mount_common import CONFIG_PATH, REPORT_DIR, load_config, newest, read_json_file, iso_now, write_json


def main() -> int:
    parse_args()
    report = build_report()
    summary_path = REPORT_DIR / "VisionGuard_helmet_mount_validation_summary.json"
    md_path = REPORT_DIR / "VisionGuard_helmet_mount_validation_report.md"
    write_json(summary_path, report)
    md_path.write_text(render_markdown(report), encoding="utf-8")
    print("HELMET_MOUNT_REPORT_BUILT")
    print(f"summary={summary_path}")
    print(f"md={md_path}")
    return 0


def build_report() -> dict[str, Any]:
    paths = {
        "preflight": newest("reports/helmet_mount/preflight_*.json"),
        "camera": newest("reports/helmet_mount/camera_check/camera_orientation_check_*.json"),
        "h30": newest("reports/helmet_mount/h30_check/h30_zero_*.json"),
        "lidar": newest("reports/helmet_mount/lidar_check/lidar_mount_*.json"),
        "g60": newest("reports/helmet_mount/g60_check/g60_status_*.json"),
        "rc12_smoke": newest("reports/helmet_mount/rc12_helmet_smoke_*.json"),
    }
    sections = {key: read_json_file(path) for key, path in paths.items()}
    statuses = {key: (value or {}).get("status", "MISSING") for key, value in sections.items()}
    overall = "FAIL" if any(v == "FAIL" for v in statuses.values()) else "WARN" if any(v in {"WARN", "MISSING"} for v in statuses.values()) else "PASS"
    camera_sheet = newest("reports/helmet_mount/camera_check/camera_contact_sheet_*.png")
    lidar_png = newest("reports/helmet_mount/lidar_check/lidar_sector_*.png")
    config = load_config()
    manual = manual_actions(sections, config)
    return {
        "generated_by": "visionguard_helmet_mount_report_builder.py",
        "timestamp": iso_now(),
        "status": overall,
        "paths": {key: str(path) if path else None for key, path in paths.items()},
        "statuses": statuses,
        "camera_contact_sheet": str(camera_sheet) if camera_sheet else None,
        "lidar_sector_png": str(lidar_png) if lidar_png else None,
        "config_path": str(CONFIG_PATH),
        "calibration_summary": calibration_summary(config),
        "manual_actions_required": manual,
        "safety_boundary": {
            "rc12_core_changed": False,
            "lidar_driver_changed": False,
            "camera_mapping_changed": False,
            "nano_arduino_changed": False,
            "alerts_enabled": False,
            "voice_commands_sent": False,
            "g60_no_fix_is_failure": False,
        },
    }


def calibration_summary(config: dict[str, Any]) -> dict[str, Any]:
    return {
        "camera": {
            role: {
                "device": item.get("device"),
                "rotate_deg": item.get("rotate_deg"),
                "flip_horizontal": item.get("flip_horizontal"),
                "flip_vertical": item.get("flip_vertical"),
                "verified_by_human": item.get("verified_by_human"),
            }
            for role, item in (config.get("camera", {}) or {}).items()
        },
        "h30": {
            "zero_calibrated": (config.get("h30", {}) or {}).get("zero_calibrated", False),
            "mount_pitch_offset_deg": (config.get("h30", {}) or {}).get("mount_pitch_offset_deg"),
            "mount_roll_offset_deg": (config.get("h30", {}) or {}).get("mount_roll_offset_deg"),
            "mount_yaw_offset_deg": (config.get("h30", {}) or {}).get("mount_yaw_offset_deg"),
            "yaw_display_only": True,
            "used_in_fusion": False,
        },
        "lidar": {
            "zero_calibrated": (config.get("lidar", {}) or {}).get("zero_calibrated", False),
            "mount_angle_offset_deg": (config.get("lidar", {}) or {}).get("mount_angle_offset_deg"),
        },
        "g60": {
            "indoor_no_fix_is_ok": (config.get("g60", {}) or {}).get("indoor_no_fix_is_ok", True),
            "used_for_risk_when_no_fix": (config.get("g60", {}) or {}).get("used_for_risk_when_no_fix", False),
        },
        "voice": config.get("voice", {}),
        "arduino_nano_alarm": config.get("arduino_nano_alarm", {}),
    }


def manual_actions(sections: dict[str, Any], config: dict[str, Any]) -> list[str]:
    actions: list[str] = []
    camera = config.get("camera", {}) or {}
    if not all((camera.get(role, {}) or {}).get("verified_by_human", False) for role in ("front_main", "rear_left", "rear_right")):
        actions.append("Manually confirm camera front/rear-left/rear-right physical direction from the contact sheet.")
    if not (config.get("h30", {}) or {}).get("zero_calibrated", False):
        actions.append("If H30 report is PASS/WARN and helmet was still, rerun H30 calibration with --write-config.")
    if not (config.get("lidar", {}) or {}).get("zero_calibrated", False):
        actions.append("Place obstacles in front/left/right/back, choose a LiDAR --angle-offset-deg if needed, then rerun with --write-config.")
    if (sections.get("g60") or {}).get("fix_valid"):
        actions.append("G60 fix was observed; still do not claim outdoor first fix unless this was outdoors under open sky.")
    else:
        actions.append("Indoor G60_NO_FIX is normal; outdoor first fix still requires open-sky validation.")
    return actions


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# VisionGuard Helmet Mount Validation Report",
        "",
        f"- generated_at: `{report['timestamp']}`",
        f"- overall_status: `{report['status']}`",
        f"- config_path: `{report['config_path']}`",
        "",
        "## Latest Inputs",
        "",
    ]
    for key, path in report["paths"].items():
        lines.append(f"- {key}: `{path}` status=`{report['statuses'].get(key)}`")
    lines.extend(["", "## Embedded Artifacts", ""])
    if report.get("camera_contact_sheet"):
        lines.append(f"- Camera contact sheet: `{report['camera_contact_sheet']}`")
        lines.append(f"![Camera contact sheet]({relative_md(report['camera_contact_sheet'])})")
    if report.get("lidar_sector_png"):
        lines.append(f"- LiDAR sector plot: `{report['lidar_sector_png']}`")
        lines.append(f"![LiDAR sector plot]({relative_md(report['lidar_sector_png'])})")
    lines.extend(["", "## Calibration Summary", ""])
    for key, value in report["calibration_summary"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Manual Actions Required", ""])
    for item in report["manual_actions_required"]:
        lines.append(f"- {item}")
    lines.extend(
        [
            "",
            "## Safety Boundary",
            "",
            "- RC12 core runtime was not changed.",
            "- LiDAR bottom driver was not changed.",
            "- Camera device mapping was not changed.",
            "- Nano/Arduino alarm module was not modified or controlled.",
            "- AI voice commands were not sent.",
            "- Alerts remain off.",
            "- G60 indoor no-fix is not a failure.",
        ]
    )
    return "\n".join(lines) + "\n"


def relative_md(path_text: str) -> str:
    try:
        return str(Path(path_text).relative_to(REPORT_DIR))
    except Exception:
        return path_text


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build helmet mount validation report")
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(main())
