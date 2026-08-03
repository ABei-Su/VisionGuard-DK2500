"""Truthfulness aggregation for RC10.3."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


def build_truthfulness_flags(field: Dict[str, Any], dataset: Dict[str, Any], ml: Dict[str, Any], voice: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "outdoor_g60_first_fix_verified": bool(field.get("outdoor_g60_first_fix_verified")),
        "outdoor_lidar_open_field_verified": bool(field.get("outdoor_lidar_open_field_verified")),
        "real_dataset_collected": int(dataset.get("real_dataset_sessions_count") or 0) > 0,
        "manual_ground_truth": bool(dataset.get("manual_ground_truth_available")),
        "pseudo_labels_only": bool(dataset.get("pseudo_labels_available")) and not bool(dataset.get("manual_ground_truth_available")),
        "custom_model_trained": bool(ml.get("custom_model_trained")),
        "mAP_verified": bool(ml.get("MAP_AVAILABLE")),
        "precision_recall_verified": bool(ml.get("precision_recall_available")),
        "stm32_connected_to_dk2500": False,
        "voice_protocol_confirmed": bool(voice.get("protocol_confirmed")),
        "voice_commands_sent": bool(voice.get("commands_sent")),
        "alerts_default": "OFF",
        "g60_no_fix_no_risk": True,
        "h30_yaw_display_only": True,
        "g60_course_display_only": True,
    }


def write_truthfulness_flags(report: Dict[str, Any], out_json: str | Path, out_md: str | Path) -> None:
    jp, mp = Path(out_json), Path(out_md)
    jp.parent.mkdir(parents=True, exist_ok=True)
    mp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    mp.write_text(
        "\n".join(["# RC10.3 Truthfulness Flags", ""] + [f"- {k}: `{v}`" for k, v in report.items()]) + "\n",
        encoding="utf-8",
    )
