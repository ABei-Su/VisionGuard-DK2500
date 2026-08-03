"""RC10.3 web state enrichment."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from visionguard.readiness.dataset_readiness import check_dataset_readiness
from visionguard.readiness.field_readiness import check_field_readiness
from visionguard.readiness.ml_readiness import check_ml_readiness
from visionguard.readiness.validation_truthfulness import build_truthfulness_flags

ROOT = Path(__file__).resolve().parents[3]


def readiness_snapshot() -> Dict[str, Any]:
    field = read_json(ROOT / "reports/rc10_3/field_readiness.json") or check_field_readiness(ROOT)
    dataset = read_json(ROOT / "reports/rc10_3/dataset_readiness.json") or check_dataset_readiness(ROOT / "datasets/visionguard")
    ml = read_json(ROOT / "reports/rc10_3/ml_readiness.json") or check_ml_readiness(ROOT / "datasets/visionguard")
    voice = voice_snapshot()
    truth = read_json(ROOT / "reports/rc10_3/truthfulness_flags.json") or build_truthfulness_flags(field, dataset, ml, voice)
    return {"field": field, "dataset": dataset, "ml": ml, "voice": voice, "truthfulness": truth}


def voice_snapshot() -> Dict[str, Any]:
    return read_json(ROOT / "reports/rc10_3/voice_module_status.json") or read_json(ROOT / "reports/rc10/voice_module_status.json") or {
        "candidate_port": "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0",
        "candidate_present": None,
        "readable_baud": [],
        "protocol_confirmed": False,
        "read_only": True,
        "commands_sent": False,
        "control_enabled": False,
        "alert_output_enabled": False,
        "status": "VOICE_PROTOCOL_UNKNOWN_READ_ONLY",
    }


def enrich_state(state: Dict[str, Any]) -> Dict[str, Any]:
    enriched = dict(state)
    ready = readiness_snapshot()
    enriched["readiness"] = ready
    enriched["voice"] = ready["voice"]
    enriched["truthfulness"] = ready["truthfulness"]
    enriched.setdefault("alerts", {"enabled": False, "stm32_connected_to_dk2500": False})
    return enriched


def read_json(path: Path) -> Dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None

