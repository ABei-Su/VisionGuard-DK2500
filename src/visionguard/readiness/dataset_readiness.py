"""Dataset readiness checks that keep pseudo labels distinct from truth."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict


def check_dataset_readiness(root: str | Path = "datasets/visionguard") -> Dict[str, Any]:
    base = Path(root)
    real_sessions = sorted((base / "sessions").glob("*"))
    demo_sessions = sorted((base / "demo_sessions").glob("*"))
    accepted = 0
    pseudo = 0
    sessions_with_frames = 0
    sessions_with_detections = 0
    sessions_with_reviews = 0
    for session in real_sessions:
        if (session / "metadata" / "frames.csv").exists():
            sessions_with_frames += 1
        if (session / "metadata" / "detections.csv").exists():
            sessions_with_detections += 1
        review = session / "metadata" / "labels_review.csv"
        if review.exists():
            sessions_with_reviews += 1
            with review.open("r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    if (row.get("human_status") or "").strip().lower() == "accepted":
                        accepted += 1
                    else:
                        pseudo += 1
    return {
        "real_dataset_sessions_count": len(real_sessions),
        "demo_dataset_sessions_count": len(demo_sessions),
        "sessions_with_frames": sessions_with_frames,
        "sessions_with_detections": sessions_with_detections,
        "sessions_with_reviews": sessions_with_reviews,
        "accepted_labels_count": accepted,
        "pseudo_or_unreviewed_labels_count": pseudo,
        "manual_ground_truth_available": accepted > 0,
        "pseudo_labels_available": pseudo > 0 or sessions_with_detections > 0,
        "demo_sessions_are_not_ground_truth": True,
        "status": "READY_FOR_REVIEW" if real_sessions else "NO_REAL_DATASET",
    }


def write_dataset_readiness(report: Dict[str, Any], out_json: str | Path, out_md: str | Path) -> None:
    jp, mp = Path(out_json), Path(out_md)
    jp.parent.mkdir(parents=True, exist_ok=True)
    mp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    mp.write_text(
        "\n".join(
            [
                "# RC10.3 Dataset Readiness",
                "",
                f"- Real dataset sessions: `{report['real_dataset_sessions_count']}`",
                f"- Demo dataset sessions: `{report['demo_dataset_sessions_count']}`",
                f"- Accepted human labels: `{report['accepted_labels_count']}`",
                f"- Manual ground truth available: `{report['manual_ground_truth_available']}`",
                f"- Pseudo labels available: `{report['pseudo_labels_available']}`",
                "",
                "Pseudo labels and demo sessions are not manual ground truth.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

