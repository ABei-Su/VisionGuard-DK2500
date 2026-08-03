#!/usr/bin/env python3
"""Build RC10.4 status report without claiming unverified validation."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.readiness.dataset_readiness import check_dataset_readiness
from visionguard.readiness.field_readiness import check_field_readiness
from visionguard.readiness.ml_readiness import check_ml_readiness
from visionguard.readiness.validation_truthfulness import build_truthfulness_flags, write_truthfulness_flags
from visionguard.web.rc10_4_state import voice_snapshot


def main() -> int:
    args = parse_args()
    out_json = resolve(args.out_json)
    out_md = resolve(args.out_md)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    field = check_field_readiness(ROOT)
    dataset = check_dataset_readiness(ROOT)
    ml = check_ml_readiness(ROOT)
    voice = voice_snapshot()
    truth = build_truthfulness_flags(field, dataset, ml, voice)
    report: Dict[str, Any] = {
        "timestamp": time.time(),
        "stage": "RC10.4 Visual Hard Redesign + Web Render Fix",
        "field_readiness": field,
        "dataset_readiness": dataset,
        "ml_readiness": ml,
        "voice": voice,
        "truthfulness": truth,
        "safety_boundaries": {
            "alerts_opened": False,
            "stm32_controlled": False,
            "voice_commands_sent": bool(voice.get("commands_sent", False)),
            "fusion_algorithm_modified": False,
            "sensor_bottom_layer_modified": False,
        },
    }
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    out_md.write_text(to_md(report), encoding="utf-8")
    write_truthfulness_flags(truth, out_json.parent / "truthfulness_flags.json", out_json.parent / "truthfulness_flags.md")
    print(f"RC10_4_STATUS_REPORT_DONE out_json={out_json} out_md={out_md}")
    return 0


def to_md(report: Dict[str, Any]) -> str:
    f = report["field_readiness"]
    d = report["dataset_readiness"]
    m = report["ml_readiness"]
    v = report["voice"]
    t = report["truthfulness"]
    return "\n".join(
        [
            "# VisionGuard RC10.4 Status Report",
            "",
            "- visual redesign: blue-black / no brown main UI",
            f"- outdoor G60 first fix verified: {f.get('outdoor_g60_first_fix_verified')}",
            f"- outdoor LiDAR open-field verified: {f.get('outdoor_lidar_open_field_verified')}",
            f"- manual ground truth: {d.get('manual_ground_truth_available')}",
            f"- accepted labels: {d.get('accepted_labels_count')}",
            f"- TRAINING_READY: {m.get('TRAINING_READY')}",
            f"- custom model trained: {m.get('custom_model_trained')}",
            f"- MAP_AVAILABLE: {m.get('MAP_AVAILABLE')}",
            f"- precision/recall available: {m.get('precision_recall_available')}",
            f"- voice candidate present: {v.get('candidate_present')}",
            f"- voice readable baud: {v.get('readable_baud')}",
            f"- voice protocol confirmed: {v.get('protocol_confirmed')}",
            f"- voice commands sent: {v.get('commands_sent')}",
            f"- alerts opened: {report['safety_boundaries']['alerts_opened']}",
            f"- STM32 controlled: {report['safety_boundaries']['stm32_controlled']}",
            "",
            "## Truthfulness",
            "No field/G60/LiDAR/annotation/training/mAP result is marked complete without real evidence.",
            json.dumps(t, ensure_ascii=False, indent=2),
        ]
    )


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="RC10.4 status report")
    p.add_argument("--out-md", default="reports/rc10_4/rc10_4_status_report.md")
    p.add_argument("--out-json", default="reports/rc10_4/rc10_4_status_report.json")
    return p.parse_args()


def resolve(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else ROOT / p


if __name__ == "__main__":
    raise SystemExit(main())
