from __future__ import annotations

from typing import Any, Dict, List


def mission_checklist() -> List[Dict[str, Any]]:
    return [
        item("indoor_sensor_chain", "Indoor sensor chain", "READY", "RC8/RC9/RC10/RC11 artifacts available"),
        item("operator_console", "Product console", "READY", "RC12 local pages render headless"),
        item("web_dashboard", "Web dashboard", "READY", "Standard-library server and static UI"),
        item("field_g60_first_fix", "Outdoor G60 first fix", "NOT_VERIFIED", "Requires open-sky field test"),
        item("field_lidar_open_area", "LiDAR open-field validation", "NOT_VERIFIED", "Requires open-field log/session"),
        item("human_annotation", "Human label review", "BLOCKED", "Human truth review not connected"),
        item("custom_training", "Custom YOLO training", "BLOCKED", "Manual truth review not connected"),
        item("eval_map_pr", "mAP / precision / recall", "BLOCKED", "No formal offline evaluation report"),
        item("voice_protocol", "Voice protocol integration", "READ_ONLY", "USB probe only; no commands sent"),
    ]


def item(key: str, title: str, status: str, note: str) -> Dict[str, Any]:
    return {"key": key, "title": title, "status": status, "note": note}

