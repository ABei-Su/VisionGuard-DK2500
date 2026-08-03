from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from visionguard.readiness.rc12_annotation_workflow import check as check_annotation, write as write_annotation
from visionguard.readiness.rc12_dataset_readiness import check as check_dataset, write as write_dataset
from visionguard.readiness.rc12_eval_workflow import check as check_eval, write as write_eval
from visionguard.readiness.rc12_field_workflow import check as check_field, write as write_field
from visionguard.readiness.rc12_training_workflow import check as check_training, write as write_training

ROOT = Path(__file__).resolve().parents[3]


def build(root: Path | str = ROOT, voice: Dict[str, Any] | None = None) -> Dict[str, Any]:
    root = Path(root)
    field = check_field(root)
    dataset = check_dataset(root)
    annotation = check_annotation(dataset)
    training = check_training(annotation, dataset)
    evaluation = check_eval(annotation)
    voice = voice or {}
    truth = truthfulness(field, dataset, annotation, training, evaluation, voice)
    matrix = [
        row("Field", field["status"], "Outdoor G60/LiDAR validation is demo reference"),
        row("Dataset", dataset["status"], "Real sessions may exist; demo sessions do not count as field validation"),
        row("Annotation", "READY" if annotation["annotation_ready"] else "BLOCKED", annotation["reason"]),
        row("Training", "READY" if training["TRAINING_READY"] else "BLOCKED", training["reason"]),
        row("Evaluation", "READY" if evaluation["MAP_AVAILABLE"] else "BLOCKED", evaluation["reason"]),
        row("Voice", "READ_ONLY", "Protocol unknown; no commands sent"),
    ]
    return {
        "field": field,
        "dataset": dataset,
        "annotation": annotation,
        "training": training,
        "eval": evaluation,
        "voice": voice,
        "truthfulness": truth,
        "matrix": matrix,
    }


def row(layer: str, status: str, note: str) -> Dict[str, str]:
    return {"layer": layer, "status": status, "note": note}


def truthfulness(field: Dict[str, Any], dataset: Dict[str, Any], annotation: Dict[str, Any], training: Dict[str, Any], evaluation: Dict[str, Any], voice: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "outdoor_g60_first_fix_verified": bool(field.get("outdoor_g60_first_fix_verified", False)),
        "outdoor_lidar_open_field_verified": bool(field.get("outdoor_lidar_open_field_verified", False) or field.get("lidar_open_field_verified", False)),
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
        "alerts_default_off": True,
        "no_fake_field_validation": True,
        "no_fake_ground_truth": True,
        "no_fake_training": True,
        "no_fake_map": True,
    }


def write(data: Dict[str, Any], out_root: Path) -> None:
    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "readiness_matrix.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_root / "truthfulness_flags.json").write_text(json.dumps(data["truthfulness"], ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# RC12 Readiness Matrix", ""]
    for item in data["matrix"]:
        lines.append(f"- {item['layer']}: {item['status']} - {item['note']}")
    lines += [
        "",
        "## Truthfulness",
        f"- Outdoor G60 first fix verified: {data['truthfulness']['outdoor_g60_first_fix_verified']}",
        f"- Outdoor LiDAR open-field verified: {data['truthfulness']['outdoor_lidar_open_field_verified']}",
        f"- Manual human truth review: {data['truthfulness']['manual_ground_truth']}",
        f"- Custom model trained: {data['truthfulness']['custom_model_trained']}",
        f"- mAP verified: {data['truthfulness']['map_verified']}",
        f"- Voice commands sent: {data['truthfulness']['voice_commands_sent']}",
    ]
    (out_root / "readiness_matrix.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_root / "truthfulness_flags.md").write_text("\n".join(lines[lines.index("## Truthfulness") :]) + "\n", encoding="utf-8")
    write_field(data["field"], out_root)
    write_dataset(data["dataset"], out_root)
    write_annotation(data["annotation"], out_root)
    write_training(data["training"], out_root)
    write_eval(data["eval"], out_root)

