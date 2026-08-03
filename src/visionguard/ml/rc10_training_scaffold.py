"""Training readiness scaffold.

This module does not train models. It only checks whether real accepted human
labels exist and writes a readiness plan.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Dict


def check_training_readiness(datasets_root: str | Path = "datasets/visionguard") -> Dict[str, Any]:
    root = Path(datasets_root)
    accepted = 0
    pseudo_or_unreviewed = 0
    sessions = []
    for review in sorted(root.glob("sessions/*/metadata/labels_review.csv")):
        sessions.append(str(review.parents[1]))
        with review.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                status = (row.get("human_status") or "").strip().lower()
                if status == "accepted":
                    accepted += 1
                else:
                    pseudo_or_unreviewed += 1
    ready = accepted > 0
    return {
        "TRAINING_READY": ready,
        "reason": "HAS_ACCEPTED_HUMAN_LABELS" if ready else "NO_MANUAL_GROUND_TRUTH",
        "accepted_human_labels": accepted,
        "pseudo_or_unreviewed_labels": pseudo_or_unreviewed,
        "sessions_with_review": sessions,
        "pseudo_only": accepted == 0 and pseudo_or_unreviewed > 0,
        "manual_ground_truth": ready,
        "custom_model_trained": False,
        "training_executed": False,
    }

