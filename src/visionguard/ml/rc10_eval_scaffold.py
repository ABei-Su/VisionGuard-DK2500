"""Evaluation readiness scaffold.

This module does not calculate mAP unless real ground truth and predictions are
provided in a future stage.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict


def check_eval_readiness(datasets_root: str | Path = "datasets/visionguard") -> Dict[str, Any]:
    root = Path(datasets_root)
    accepted_exists = False
    for review in root.glob("sessions/*/metadata/labels_review.csv"):
        text = review.read_text(encoding="utf-8", errors="ignore")
        if ",accepted," in text or text.rstrip().endswith(",accepted"):
            accepted_exists = True
            break
    return {
        "MAP_AVAILABLE": False,
        "precision_recall_available": False,
        "reason": "EVAL_NOT_RUN" if accepted_exists else "NO_GROUND_TRUTH",
        "manual_ground_truth": accepted_exists,
        "predictions_available": False,
        "map_precision_recall_verified": False,
    }

