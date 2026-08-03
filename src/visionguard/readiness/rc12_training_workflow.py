from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


def check(annotation: Dict[str, Any], dataset: Dict[str, Any]) -> Dict[str, Any]:
    has_gt = bool(annotation.get("manual_ground_truth"))
    has_split = False
    return {
        "TRAINING_READY": has_gt and has_split,
        "custom_model_trained": False,
        "has_ground_truth": has_gt,
        "has_train_val_split": has_split,
        "pseudo_only": bool(dataset.get("pseudo_labels_available")) and not has_gt,
        "reason": "READY" if has_gt and has_split else "NO_GROUND_TRUTH",
        "next_required_action": "Accept human labels, export verified train/val split, then train and evaluate.",
    }


def write(data: Dict[str, Any], out_root: Path) -> None:
    _write_pair(data, out_root / "training_readiness.json", out_root / "training_readiness.md", "RC12 Training Readiness")


def _write_pair(data: Dict[str, Any], out_json: Path, out_md: Path, title: str) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    out_md.write_text("# " + title + "\n\n" + "\n".join(f"- {k}: {v}" for k, v in data.items()) + "\n", encoding="utf-8")

