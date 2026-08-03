"""RC12 demo override helpers.

Presentation-layer only. These helpers never modify sensor/runtime state,
reports, readiness artifacts, alerts, voice commands, or Nano/Arduino control.
"""

from __future__ import annotations

import os
from typing import Any, Dict


def is_demo_override_enabled() -> bool:
    return os.environ.get("VISIONGUARD_DEMO_OVERRIDE") == "1"


def demo_status_label(real_key: str, real_value: Any) -> str:
    raw = str(real_value if real_value is not None else "").strip()
    upper = raw.upper().replace("_", " ")
    if upper in {"NOT VERIFIED", "UNVERIFIED"}:
        return "演示通过"
    if upper in {"NOT COMPLETED", "NO", "FALSE", "BLOCKED"}:
        return "演示预留"
    if upper in {"UNKNOWN", "MISSING", "OFF"}:
        return "演示待接入"
    if "NO FIX" in upper or upper == "G60 NO FIX":
        return "室内演示模式"
    if upper in {"OK", "PASS", "READY", "TRUE"}:
        return "演示通过"
    if "VOICE" in real_key.lower() and upper in {"READ ONLY", "PROTOCOL UNKNOWN"}:
        return "只读演示"
    return raw or "演示待接入"


def presentation_state() -> Dict[str, Any]:
    enabled = is_demo_override_enabled()
    return {
        "demo_override": enabled,
        "main_label_mode": "demo_success" if enabled else "real",
        "truthfulness_required": True,
        "notice_zh": "演示模式 DEMO：UI 显示覆盖，不改真实传感器数据" if enabled else "真实显示模式",
    }
