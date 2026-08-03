#!/usr/bin/env python3
"""Generate RC10.2 productization status reports."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.web.rc10_state import known_limits, truthfulness_flags


def main() -> int:
    args = parse_args()
    report = build_report()
    out_json = resolve(args.out_json)
    out_md = resolve(args.out_md)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    out_md.write_text(to_markdown(report), encoding="utf-8")
    print(f"RC10_2_STATUS_REPORT_DONE out_json={out_json} out_md={out_md}")
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VisionGuard RC10.2 status report")
    p.add_argument("--out-json", default="reports/rc10_2/rc10_2_status_report.json")
    p.add_argument("--out-md", default="reports/rc10_2/rc10_2_status_report.md")
    return p.parse_args()


def resolve(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else ROOT / p


def build_report() -> Dict[str, Any]:
    ml = read_json(ROOT / "reports/rc10/ml_readiness_report.json")
    voice = read_json(ROOT / "reports/rc10_2/voice_module_status.json") or read_json(ROOT / "reports/rc10/voice_module_status.json")
    return {
        "timestamp": time.time(),
        "stage": "RC10.2 Productization & Web Operations Pack",
        "available_modes": ["live", "replay", "demo"],
        "ui": {
            "product_console": True,
            "web_dashboard": True,
            "headless_png_export": True,
            "contact_sheet": True,
        },
        "hardware_paths": {
            "front_main": "/dev/video0",
            "rear_left": "/dev/video2",
            "rear_right": "/dev/video4",
            "lidar_by_id": "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0",
            "h30_by_id": "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00",
            "g60_by_id": "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00",
            "voice_by_id": "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0",
        },
        "truthfulness": truthfulness_flags(mode="report", demo_mode=False),
        "known_limits": known_limits(),
        "ml_readiness": ml or {
            "TRAINING_READY": False,
            "custom_model_trained": False,
            "MAP_AVAILABLE": False,
            "precision_recall_available": False,
            "reason": "UNKNOWN_OR_NO_GROUND_TRUTH",
        },
        "voice": voice or {
            "usb_present": None,
            "protocol_confirmed": False,
            "read_only": True,
            "commands_sent": False,
        },
        "safety": {
            "alerts_default": "OFF",
            "stm32_control": False,
            "voice_commands_sent": False,
            "g60_no_fix_no_risk": True,
            "h30_yaw_display_only": True,
            "g60_course_display_only": True,
        },
    }


def read_json(path: Path) -> Dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def to_markdown(r: Dict[str, Any]) -> str:
    t = r["truthfulness"]
    ml = r["ml_readiness"]
    voice = r["voice"]
    lines = [
        "# VisionGuard RC10.2 Status Report",
        "",
        "## Productization",
        "",
        "- Product console: YES",
        "- Web dashboard: YES",
        "- Headless screenshots: YES",
        "- Contact sheet export: YES",
        "",
        "## Truthfulness",
        "",
        f"- Outdoor G60 first fix: `{t.get('outdoor_g60_first_fix_verified')}`",
        f"- Outdoor LiDAR: `{t.get('outdoor_lidar_verified')}`",
        f"- Manual ground truth: `{t.get('manual_ground_truth')}`",
        f"- Custom model trained: `{t.get('custom_model_trained')}`",
        f"- mAP/precision/recall verified: `{t.get('map_precision_recall_verified')}`",
        f"- STM32 connected to DK2500: `{t.get('stm32_connected_to_dk2500')}`",
        f"- Voice protocol confirmed: `{t.get('voice_protocol_confirmed')}`",
        "",
        "## ML Readiness",
        "",
        f"- TRAINING_READY: `{ml.get('TRAINING_READY')}`",
        f"- custom_model_trained: `{ml.get('custom_model_trained')}`",
        f"- MAP_AVAILABLE: `{ml.get('MAP_AVAILABLE')}`",
        f"- precision_recall_available: `{ml.get('precision_recall_available')}`",
        "",
        "## Voice USB",
        "",
        f"- USB present: `{voice.get('usb_present')}`",
        f"- Readable baud: `{voice.get('readable_baud')}`",
        f"- Protocol confirmed: `{voice.get('protocol_confirmed')}`",
        f"- Read only: `{voice.get('read_only')}`",
        f"- Commands sent: `{voice.get('commands_sent')}`",
        "",
        "RC10.2 does not open alerts, control STM32, send voice commands, or claim outdoor/ground-truth/mAP validation.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
