from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


def check(dataset: Dict[str, Any]) -> Dict[str, Any]:
    accepted = int(dataset.get("accepted_labels_count") or 0)
    reviewers = int(dataset.get("reviewer_count") or 0)
    ready = accepted > 0 and reviewers > 0
    return {
        "annotation_ready": ready,
        "manual_ground_truth": ready,
        "accepted_labels_count": accepted,
        "rejected_labels_count": int(dataset.get("rejected_labels_count") or 0),
        "unreviewed_labels_count": int(dataset.get("unreviewed_labels_count") or 0),
        "reviewer_count": reviewers,
        "reason": "READY" if ready else "NO_ACCEPTED_HUMAN_LABELS",
        "next_required_action": "Human reviewer must accept labels; pseudo labels remain pseudo until accepted.",
    }


def write(data: Dict[str, Any], out_root: Path) -> None:
    _write_pair(data, out_root / "annotation_readiness.json", out_root / "annotation_readiness.md", "RC12 Annotation Readiness")


def _write_pair(data: Dict[str, Any], out_json: Path, out_md: Path, title: str) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    out_md.write_text("# " + title + "\n\n" + "\n".join(f"- {k}: {v}" for k, v in data.items()) + "\n", encoding="utf-8")

