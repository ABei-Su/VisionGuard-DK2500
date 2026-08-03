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

def check(annotation: Dict[str, Any] | None = None, dataset: Dict[str, Any] | None = None) -> Dict[str, Any]:
    annotation = annotation or {}; dataset = dataset or {}
    gt = bool(annotation.get("manual_ground_truth"))
    enough = int(dataset.get("accepted_labels_count") or 0) >= 50
    return {
        "TRAINING_READY": bool(gt and enough),
        "custom_model_trained": False,
        "manual_ground_truth": gt,
        "train_val_split_available": False,
        "training_config_available": False,
        "custom_model_artifact_found": False,
        "reason": "READY_FOR_TRAINING_PLAN" if gt and enough else "NO_GROUND_TRUTH",
    }

def write(data: Dict[str, Any], out_root: Path) -> None:
    write_report(data, out_root / "training_readiness.json", out_root / "training_readiness.md", "RC11 Training Readiness")
