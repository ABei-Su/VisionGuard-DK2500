"""RC10.3 ML readiness aggregation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from visionguard.ml.rc10_eval_scaffold import check_eval_readiness
from visionguard.ml.rc10_training_scaffold import check_training_readiness


def check_ml_readiness(root: str | Path = "datasets/visionguard") -> Dict[str, Any]:
    train = check_training_readiness(root)
    eval_report = check_eval_readiness(root)
    ready = bool(train.get("TRAINING_READY")) and bool(train.get("manual_ground_truth"))
    return {
        "TRAINING_READY": ready,
        "custom_model_trained": False,
        "MAP_AVAILABLE": False,
        "precision_recall_available": False,
        "manual_ground_truth": bool(train.get("manual_ground_truth")),
        "accepted_human_labels": int(train.get("accepted_human_labels") or 0),
        "pseudo_only": bool(train.get("pseudo_only")),
        "reason": "HAS_MANUAL_GROUND_TRUTH" if ready else "NO_GROUND_TRUTH",
        "training_scaffold": train,
        "evaluation_scaffold": eval_report,
    }


def write_ml_readiness(report: Dict[str, Any], out_json: str | Path, out_md: str | Path) -> None:
    jp, mp = Path(out_json), Path(out_md)
    jp.parent.mkdir(parents=True, exist_ok=True)
    mp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    mp.write_text(
        "\n".join(
            [
                "# RC10.3 ML Readiness",
                "",
                f"- TRAINING_READY: `{report['TRAINING_READY']}`",
                f"- Custom model trained: `{report['custom_model_trained']}`",
                f"- MAP_AVAILABLE: `{report['MAP_AVAILABLE']}`",
                f"- precision_recall_available: `{report['precision_recall_available']}`",
                f"- Reason: `{report['reason']}`",
                "",
                "This scaffold does not train models and does not verify mAP.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

