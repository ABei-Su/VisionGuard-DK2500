from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict

from visionguard.ops.rc12_data_pipeline import dataset_pipeline, live_pipeline
from visionguard.ops.rc12_event_timeline import build_timeline
from visionguard.ops.rc12_mission_workflow import mission_checklist
from visionguard.ops.rc12_sensor_topology import sensor_topology
from visionguard.readiness.rc12_readiness_matrix import build as build_matrix, write as write_matrix
from visionguard.web.rc12_state import voice_snapshot

ROOT = Path(__file__).resolve().parents[3]


def build(root: Path | str = ROOT) -> Dict[str, Any]:
    root = Path(root)
    voice = voice_snapshot()
    readiness = build_matrix(root, voice=voice)
    return {
        "timestamp": time.time(),
        "stage": "RC12 Multi-Layer Product Experience Pack",
        "showcase_features": [
            "multi-layer product console",
            "web command center",
            "perception layer",
            "safety/fusion explainability layer",
            "operations timeline",
            "sensor topology",
            "data pipeline",
            "readiness matrix",
            "voice read-only workbench",
        ],
        "ops": {
            "events": build_timeline(root),
            "mission": mission_checklist(),
            "topology": sensor_topology(root),
            "live_pipeline": live_pipeline(),
            "dataset_pipeline": dataset_pipeline(),
        },
        "readiness": readiness,
        "voice": voice,
        "performance": {
            "polling_ms": 1000,
            "frame_refresh_fps_default": 2,
            "lite_mode_supported": True,
            "state_api_uses_cached_snapshot": True,
        },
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
    write_matrix(report["readiness"], out_json.parent)
    lines = [
        "# VisionGuard RC12 Showcase Report",
        "",
        "## Product Layers",
    ]
    lines += [f"- {x}" for x in report["showcase_features"]]
    truth = report["readiness"]["truthfulness"]
    lines += [
        "",
        "## Readiness Truth",
        f"- Outdoor G60 first fix verified: {truth['outdoor_g60_first_fix_verified']}",
        f"- Outdoor LiDAR open-field verified: {truth['outdoor_lidar_open_field_verified']}",
        f"- Manual ground truth: {truth['manual_ground_truth']}",
        f"- Custom model trained: {truth['custom_model_trained']}",
        f"- mAP verified: {truth['map_verified']}",
        "",
        "## Voice Workbench",
        f"- Candidate present: {report['voice'].get('candidate_present')}",
        f"- Readable baud: {report['voice'].get('readable_baud')}",
        f"- Protocol confirmed: {report['voice'].get('protocol_confirmed')}",
        f"- Read only: {report['voice'].get('read_only')}",
        f"- Commands sent: {report['voice'].get('commands_sent')}",
        "",
        "## Performance",
        "- Web polling defaults to 1000 ms.",
        "- Frame refresh defaults to 2 FPS and lite mode can disable frame pulls.",
        "",
        "No outdoor validation, human ground truth, custom training, mAP/precision/recall, or voice control is claimed without evidence.",
    ]
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

