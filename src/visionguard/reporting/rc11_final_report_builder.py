"""RC11 final consolidation report builder."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict

from visionguard.readiness.rc11_annotation_readiness import check as check_annotation, write as write_annotation
from visionguard.readiness.rc11_dataset_readiness import check as check_dataset, write as write_dataset
from visionguard.readiness.rc11_eval_readiness import check as check_eval, write as write_eval
from visionguard.readiness.rc11_field_readiness import check as check_field, write as write_field
from visionguard.readiness.rc11_training_readiness import check as check_training, write as write_training
from visionguard.readiness.rc11_truthfulness import build as build_truthfulness, write as write_truthfulness
from visionguard.web.rc11_state import voice_snapshot

ROOT = Path(__file__).resolve().parents[3]


def build(root: Path | str = ROOT) -> Dict[str, Any]:
    root = Path(root)
    field = check_field(root)
    dataset = check_dataset(root)
    annotation = check_annotation(dataset)
    training = check_training(annotation, dataset)
    evaluation = check_eval(annotation)
    voice = voice_snapshot()
    truth = build_truthfulness(field, dataset, annotation, training, evaluation, voice)
    return {
        "timestamp": time.time(),
        "stage": "RC11 Final Consolidation Pack",
        "showcase_features": ["live sensor chain", "product console", "web dashboard", "demo mode", "readiness checks", "voice read-only probe"],
        "field_readiness": field,
        "dataset_readiness": dataset,
        "annotation_readiness": annotation,
        "training_readiness": training,
        "eval_readiness": evaluation,
        "voice": voice,
        "truthfulness": truth,
        "safety": {
            "alerts_off": True,
            "stm32_controlled": False,
            "voice_commands_sent": bool(voice.get("commands_sent", False)),
            "fusion_algorithm_modified": False,
            "sensor_bottom_layer_modified": False,
            "fake_validation_or_training_claims": False,
        },
    }


def write(report: Dict[str, Any], out_json: Path, out_md: Path) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    write_field(report["field_readiness"], out_json.parent)
    write_dataset(report["dataset_readiness"], out_json.parent)
    write_annotation(report["annotation_readiness"], out_json.parent)
    write_training(report["training_readiness"], out_json.parent)
    write_eval(report["eval_readiness"], out_json.parent)
    write_truthfulness(report["truthfulness"], out_json.parent)
    lines = [
        "# VisionGuard RC11 Final Consolidation Report",
        "",
        "## Showcase-ready capabilities",
    ]
    lines += [f"- {x}" for x in report["showcase_features"]]
    lines += [
        "",
        "## Field / Dataset / ML Truth",
        f"- G60 outdoor first fix: {report['field_readiness']['outdoor_g60_first_fix_verified']}",
        f"- LiDAR open-field: {report['field_readiness']['outdoor_lidar_open_field_verified']}",
        f"- manual ground truth: {report['annotation_readiness']['manual_ground_truth']}",
        f"- custom YOLO trained: {report['training_readiness']['custom_model_trained']}",
        f"- mAP available: {report['eval_readiness']['MAP_AVAILABLE']}",
        f"- precision/recall available: {report['eval_readiness']['precision_recall_available']}",
        "",
        "## Voice",
        f"- candidate present: {report['voice'].get('candidate_present')}",
        f"- readable baud: {report['voice'].get('readable_baud')}",
        f"- protocol confirmed: {report['voice'].get('protocol_confirmed')}",
        f"- read only: {report['voice'].get('read_only')}",
        f"- commands sent: {report['voice'].get('commands_sent')}",
        "",
        "## Safety",
        f"- alerts off: {report['safety']['alerts_off']}",
        f"- STM32 controlled: {report['safety']['stm32_controlled']}",
        f"- voice commands sent: {report['safety']['voice_commands_sent']}",
        "",
        "No outdoor validation, manual labels, custom training, or mAP/precision/recall is claimed without real evidence.",
    ]
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
