from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


def check(annotation: Dict[str, Any]) -> Dict[str, Any]:
    has_gt = bool(annotation.get("manual_ground_truth"))
    return {
        "MAP_AVAILABLE": False,
        "precision_recall_available": False,
        "has_predictions": False,
        "has_ground_truth": has_gt,
        "has_eval_report": False,
        "reason": "READY" if has_gt else "NO_GROUND_TRUTH",
        "next_required_action": "Create held-out ground-truth eval set and predictions before mAP/precision/recall.",
    }


def write(data: Dict[str, Any], out_root: Path) -> None:
    _write_pair(data, out_root / "eval_readiness.json", out_root / "eval_readiness.md", "RC12 Evaluation Readiness")


def _write_pair(data: Dict[str, Any], out_json: Path, out_md: Path, title: str) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    out_md.write_text("# " + title + "\n\n" + "\n".join(f"- {k}: {v}" for k, v in data.items()) + "\n", encoding="utf-8")

