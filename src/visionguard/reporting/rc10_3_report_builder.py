"""RC10.3 status report builder."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict

from visionguard.readiness.dataset_readiness import check_dataset_readiness
from visionguard.readiness.field_readiness import check_field_readiness
from visionguard.readiness.ml_readiness import check_ml_readiness
from visionguard.readiness.validation_truthfulness import build_truthfulness_flags


def build_report(root: str | Path = ".") -> Dict[str, Any]:
    base = Path(root)
    field = read_json(base / "reports/rc10_3/field_readiness.json") or check_field_readiness(base)
    dataset = read_json(base / "reports/rc10_3/dataset_readiness.json") or check_dataset_readiness(base / "datasets/visionguard")
    ml = read_json(base / "reports/rc10_3/ml_readiness.json") or check_ml_readiness(base / "datasets/visionguard")
    voice = read_json(base / "reports/rc10_3/voice_module_status.json") or {
        "candidate_port": "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0",
        "candidate_present": None,
        "readable_baud": [],
        "protocol_confirmed": False,
        "read_only": True,
        "commands_sent": False,
    }
    truth = read_json(base / "reports/rc10_3/truthfulness_flags.json") or build_truthfulness_flags(field, dataset, ml, voice)
    return {
        "timestamp": time.time(),
        "stage": "RC10.3 Visual Redesign + Field/ML/Voice Readiness Pack",
        "field_readiness": field,
        "dataset_readiness": dataset,
        "ml_readiness": ml,
        "voice": voice,
        "truthfulness": truth,
        "safety_boundaries": {
            "alerts_opened": False,
            "stm32_controlled": False,
            "voice_commands_sent": bool(voice.get("commands_sent")),
            "fusion_algorithm_modified": False,
            "sensor_bottom_layer_modified": False,
        },
    }


def write_report(report: Dict[str, Any], out_json: str | Path, out_md: str | Path) -> None:
    jp, mp = Path(out_json), Path(out_md)
    jp.parent.mkdir(parents=True, exist_ok=True)
    mp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    t = report["truthfulness"]
    ml = report["ml_readiness"]
    v = report["voice"]
    lines = [
        "# VisionGuard RC10.3 Status Report",
        "",
        "## Verification Boundaries",
        "",
        f"- Outdoor G60 first fix verified: `{t.get('outdoor_g60_first_fix_verified')}`",
        f"- Outdoor LiDAR open-field verified: `{t.get('outdoor_lidar_open_field_verified')}`",
        f"- Manual ground truth: `{t.get('manual_ground_truth')}`",
        f"- Custom model trained: `{t.get('custom_model_trained')}`",
        f"- mAP verified: `{t.get('mAP_verified')}`",
        f"- Precision/recall verified: `{t.get('precision_recall_verified')}`",
        "",
        "## ML Readiness",
        "",
        f"- TRAINING_READY: `{ml.get('TRAINING_READY')}`",
        f"- MAP_AVAILABLE: `{ml.get('MAP_AVAILABLE')}`",
        f"- precision_recall_available: `{ml.get('precision_recall_available')}`",
        f"- reason: `{ml.get('reason')}`",
        "",
        "## Voice USB",
        "",
        f"- candidate_present: `{v.get('candidate_present')}`",
        f"- readable_baud: `{v.get('readable_baud')}`",
        f"- protocol_confirmed: `{v.get('protocol_confirmed')}`",
        f"- read_only: `{v.get('read_only')}`",
        f"- commands_sent: `{v.get('commands_sent')}`",
        "",
        "RC10.3 is a UI/readiness/report layer. It does not fake field results, training, or evaluation.",
        "",
    ]
    mp.write_text("\n".join(lines), encoding="utf-8")


def read_json(path: Path) -> Dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None

