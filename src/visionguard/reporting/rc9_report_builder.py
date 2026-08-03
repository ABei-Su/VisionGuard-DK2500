from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def latest_file(pattern: str) -> str:
    files = sorted(Path(".").glob(pattern), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
    return str(files[0]) if files else "unknown"


def _contains(path: str, token: str) -> bool:
    p = Path(path)
    if not p.exists():
        return False
    try:
        return token in p.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return False


def build_status_report() -> dict[str, Any]:
    rc8_yolo = latest_file("logs/rc8/rc8_live_headless_yolo_real_20s.txt")
    rc9_stability = latest_file("logs/rc9/rc9_stability_60s.txt")
    rc9_voice = latest_file("logs/rc9/rc9_voice_probe_readonly.txt")
    latest_rc8_recording = latest_file("recordings/rc8/*.csv")
    latest_dataset = latest_file("datasets/visionguard/sessions/*")
    data = {
        "indoor_validation": "YES",
        "outdoor_validation": "NOT VERIFIED",
        "g60_outdoor_first_fix": "NOT VERIFIED",
        "lidar_open_field_validation": "NOT VERIFIED",
        "stm32_alert_integration": "NOT CONNECTED TO DK2500",
        "ai_voice_protocol": "UNKNOWN / READ_ONLY_PROBE_ONLY",
        "custom_model_trained": "NO",
        "manual_ground_truth": "NO",
        "pseudo_labels": "YES" if latest_dataset != "unknown" else "unknown",
        "map_precision_recall": "NOT VERIFIED",
        "alerts_default": "OFF",
        "g60_no_fix_no_risk": "YES",
        "h30_yaw_display_only": "YES",
        "g60_course_display_only": "YES",
        "rc8_yolo_real_log": rc8_yolo,
        "rc8_yolo_real_available": _contains(rc8_yolo, "YOLO_REAL_AVAILABLE=True"),
        "rc9_stability_log": rc9_stability,
        "rc9_stability_warn_or_pass": "WARN" if _contains(rc9_stability, "RC9_STABILITY_WARN") else ("PASS" if _contains(rc9_stability, "RC9_STABILITY_PASS") else "unknown"),
        "rc9_voice_probe_log": rc9_voice,
        "latest_rc8_recording": latest_rc8_recording,
        "latest_dataset_session": latest_dataset,
        "known_warnings": [
            "Indoor G60_NO_FIX is normal and not a failure.",
            "Camera FPS may be lower after replug and should be monitored.",
            "VIDIOC_QBUF Bad file descriptor during exit is treated as camera release warning if main_flow_ok=True.",
        ],
    }
    return data


def write_status_report(out_md: str | Path, out_json: str | Path) -> dict[str, Any]:
    data = build_status_report()
    md = Path(out_md)
    js = Path(out_json)
    md.parent.mkdir(parents=True, exist_ok=True)
    js.parent.mkdir(parents=True, exist_ok=True)
    js.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lines = [
        "# VisionGuard RC9 Indoor Completion Status Report",
        "",
        "## Truthful Status",
        f"- Indoor validation: {data['indoor_validation']}",
        f"- Outdoor validation: {data['outdoor_validation']}",
        f"- G60 outdoor first fix: {data['g60_outdoor_first_fix']}",
        f"- LiDAR open-field validation: {data['lidar_open_field_validation']}",
        f"- STM32 alert integration: {data['stm32_alert_integration']}",
        f"- AI voice protocol: {data['ai_voice_protocol']}",
        f"- Custom model trained: {data['custom_model_trained']}",
        f"- Manual ground truth: {data['manual_ground_truth']}",
        f"- mAP/precision/recall: {data['map_precision_recall']}",
        "",
        "## Safety Flags",
        f"- Alerts default: {data['alerts_default']}",
        f"- G60 no-fix no-risk: {data['g60_no_fix_no_risk']}",
        f"- H30 yaw display only: {data['h30_yaw_display_only']}",
        f"- G60 course display only: {data['g60_course_display_only']}",
        "",
        "## Latest Artifacts",
        f"- RC8 YOLO real log: `{data['rc8_yolo_real_log']}`",
        f"- RC9 stability log: `{data['rc9_stability_log']}`",
        f"- RC9 voice probe log: `{data['rc9_voice_probe_log']}`",
        f"- Latest RC8 recording: `{data['latest_rc8_recording']}`",
        f"- Latest dataset session: `{data['latest_dataset_session']}`",
        "",
        "## Known Warnings",
    ]
    lines.extend(f"- {item}" for item in data["known_warnings"])
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return data
