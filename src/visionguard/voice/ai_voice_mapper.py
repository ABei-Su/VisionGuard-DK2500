from __future__ import annotations

from typing import Any

from visionguard.voice.ai_voice_protocol import keyword_for_id, normalize_command_id


def map_voice_id_to_action(command_id: str, profile: dict[str, Any]) -> dict[str, Any]:
    cid = normalize_command_id(command_id)
    mapping = keyword_for_id(cid, profile)
    mapped = {
        "command_id": cid,
        "keyword": mapping.get("keyword", "unknown_command"),
        "action": mapping.get("action", "unknown_command"),
        "safety": mapping.get("safety", "UNKNOWN"),
        "known": bool(mapping.get("known")),
        "initial_enable": bool(mapping.get("initial_enable")),
        "allowed": False,
        "decision": "unknown_command",
        "commands_sent": False,
        "control_enabled": False,
        "direct_alerts": False,
        "direct_nano_arduino_control": False,
    }
    return apply_safety_gate(mapped, profile)


def apply_safety_gate(mapped: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    safety = str(mapped.get("safety", "UNKNOWN"))
    profile_safety = profile.get("safety") or {}
    mapped["commands_sent"] = False
    mapped["control_enabled"] = False
    mapped["direct_alerts"] = False
    mapped["direct_nano_arduino_control"] = False
    if not mapped.get("known"):
        mapped["allowed"] = False
        mapped["decision"] = "unknown_command"
    elif safety == "SAFE_UI" and mapped.get("initial_enable"):
        mapped["allowed"] = True
        mapped["decision"] = "allowed_ui_only"
    elif safety in {"RISKY_MOTION", "RISKY_OUTPUT", "RISKY_CONTROL"}:
        mapped["allowed"] = False
        mapped["decision"] = "log_only_blocked"
    else:
        mapped["allowed"] = False
        mapped["decision"] = "blocked_by_default"
    if profile_safety.get("direct_alerts") is not False:
        mapped["direct_alerts"] = False
    if profile_safety.get("direct_nano_arduino_control") is not False:
        mapped["direct_nano_arduino_control"] = False
    return mapped
