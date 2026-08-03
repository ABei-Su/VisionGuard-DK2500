from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[3]

def write_report(data: Dict[str, Any], out_json: Path, out_md: Path, title: str) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# {title}", ""] + [f"- {k}: {v}" for k, v in data.items() if not isinstance(v, (dict, list))]
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

def build(field: Dict[str, Any], dataset: Dict[str, Any], annotation: Dict[str, Any], training: Dict[str, Any], evaluation: Dict[str, Any], voice: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "outdoor_g60_first_fix_verified": bool(field.get("outdoor_g60_first_fix_verified", False)),
        "outdoor_lidar_open_field_verified": bool(field.get("outdoor_lidar_open_field_verified", False)),
        "real_dataset_collected": int(dataset.get("real_dataset_sessions_count") or 0) > 0,
        "manual_ground_truth": bool(annotation.get("manual_ground_truth", False)),
        "pseudo_labels_only": bool(dataset.get("pseudo_labels_available", False)) and not bool(annotation.get("manual_ground_truth", False)),
        "annotation_ready": bool(annotation.get("annotation_ready", False)),
        "training_ready": bool(training.get("TRAINING_READY", False)),
        "custom_model_trained": bool(training.get("custom_model_trained", False)),
        "map_verified": bool(evaluation.get("MAP_AVAILABLE", False)),
        "precision_recall_verified": bool(evaluation.get("precision_recall_available", False)),
        "stm32_connected_to_dk2500": False,
        "voice_protocol_confirmed": bool(voice.get("protocol_confirmed", False)),
        "voice_commands_sent": bool(voice.get("commands_sent", False)),
        "alerts_default": "OFF",
        "g60_no_fix_no_risk": True,
        "h30_yaw_display_only": True,
        "g60_course_display_only": True,
    }

def write(data: Dict[str, Any], out_root: Path) -> None:
    write_report(data, out_root / "truthfulness_flags.json", out_root / "truthfulness_flags.md", "RC11 Truthfulness Flags")
