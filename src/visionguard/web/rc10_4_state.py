"""RC10.4 state enrichment for web and preview APIs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from visionguard.readiness.dataset_readiness import check_dataset_readiness
from visionguard.readiness.field_readiness import check_field_readiness
from visionguard.readiness.ml_readiness import check_ml_readiness
from visionguard.readiness.validation_truthfulness import build_truthfulness_flags

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "reports" / "rc10_4"


def _read_json(path: Path) -> Dict[str, Any] | None:
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
    except Exception:
        return None
    return None


def voice_snapshot() -> Dict[str, Any]:
    data = _read_json(REPORTS / "voice_module_status.json") or _read_json(ROOT / "reports" / "rc10_3" / "voice_module_status.json")
    if data:
        data.setdefault("read_only", True)
        data.setdefault("commands_sent", False)
        data.setdefault("control_enabled", False)
        data.setdefault("alert_output_enabled", False)
        data.setdefault("protocol_confirmed", False)
        data.setdefault("status", "USB_PRESENT_PROTOCOL_UNKNOWN" if data.get("candidate_present") else "USB_NOT_FOUND")
        return data
    return {
        "candidate_port": "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0",
        "candidate_present": False,
        "readable_baud": [],
        "protocol_confirmed": False,
        "read_only": True,
        "commands_sent": False,
        "control_enabled": False,
        "alert_output_enabled": False,
        "status": "USB_UNKNOWN_PROTOCOL_UNKNOWN",
    }


def readiness_snapshot() -> Dict[str, Any]:
    field = _read_json(REPORTS / "field_readiness.json") or check_field_readiness(ROOT)
    dataset = _read_json(REPORTS / "dataset_readiness.json") or check_dataset_readiness(ROOT)
    ml = _read_json(REPORTS / "ml_readiness.json") or check_ml_readiness(ROOT)
    voice = voice_snapshot()
    truth = _read_json(REPORTS / "truthfulness_flags.json") or build_truthfulness_flags(field, dataset, ml, voice)
    return {"field": field, "dataset": dataset, "ml": ml, "truthfulness": truth}


def enrich_state(state: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(state or {})
    voice = voice_snapshot()
    readiness = readiness_snapshot()
    truth = readiness.get("truthfulness", {})
    out["voice"] = voice
    out["readiness"] = readiness
    out["truthfulness"] = {
        **truth,
        "outdoor_validation": "NOT VERIFIED",
        "manual_ground_truth": False,
        "custom_model_trained": False,
        "map_precision_recall_verified": False,
        "voice_protocol_confirmed": bool(voice.get("protocol_confirmed", False)),
        "voice_commands_sent": bool(voice.get("commands_sent", False)),
        "demo_mode": bool(out.get("demo_mode", str(out.get("mode", "")).upper() == "DEMO")),
    }
    previous_limits = out.get("known_limits")
    if not isinstance(previous_limits, dict):
        previous_limits = {"source": previous_limits or []}
    previous_limits.update(
        {
            "outdoor_g60_first_fix": "NOT VERIFIED",
            "outdoor_lidar_open_field": "NOT VERIFIED",
            "manual_ground_truth": "NO",
            "custom_model_trained": "NO",
            "map_precision_recall": "NOT VERIFIED",
            "stm32": "NOT CONNECTED",
            "voice_protocol": "UNKNOWN",
        }
    )
    out["known_limits"] = previous_limits
    out.setdefault("alerts", {"enabled": False, "status": "OFF"})
    return out
