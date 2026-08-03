from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[3]


def check(root: Path | str = ROOT) -> Dict[str, Any]:
    root = Path(root)
    sessions_root = root / "datasets" / "visionguard" / "sessions"
    demo_root = root / "datasets" / "visionguard" / "demo_sessions"
    sessions = sorted(p for p in sessions_root.glob("*") if p.is_dir()) if sessions_root.exists() else []
    demos = sorted(p for p in demo_root.glob("*") if p.is_dir()) if demo_root.exists() else []
    accepted = rejected = unreviewed = reviewer_count = 0
    reviewers: set[str] = set()
    labels_files = []
    for sess in sessions:
        lf = sess / "metadata" / "labels_review.csv"
        if not lf.exists():
            continue
        labels_files.append(str(lf))
        with lf.open(newline="", encoding="utf-8", errors="ignore") as f:
            for row in csv.DictReader(f):
                status = (row.get("human_status") or "unreviewed").strip().lower()
                if status == "accepted":
                    accepted += 1
                elif status == "rejected":
                    rejected += 1
                else:
                    unreviewed += 1
                reviewer = (row.get("reviewer") or "").strip()
                if reviewer:
                    reviewers.add(reviewer)
    reviewer_count = len(reviewers)
    frames = sum(1 for s in sessions if (s / "metadata" / "frames.csv").exists())
    detections = sum(1 for s in sessions if (s / "metadata" / "detections.csv").exists())
    return {
        "real_dataset_sessions_count": len(sessions),
        "demo_dataset_sessions_count": len(demos),
        "sessions_with_frames": frames,
        "sessions_with_detections": detections,
        "labels_review_files_count": len(labels_files),
        "labels_review_files": labels_files,
        "pseudo_labels_available": detections > 0 or unreviewed > 0,
        "manual_ground_truth_available": accepted > 0,
        "accepted_labels_count": accepted,
        "rejected_labels_count": rejected,
        "unreviewed_labels_count": unreviewed,
        "reviewer_count": reviewer_count,
        "demo_sessions_are_not_ground_truth": True,
        "status": "READINESS_ONLY" if sessions else "NO_REAL_DATASET",
        "next_required_action": "Collect real sessions and accept human-reviewed labels before training/evaluation claims.",
    }


def write(data: Dict[str, Any], out_root: Path) -> None:
    _write_pair(data, out_root / "dataset_readiness.json", out_root / "dataset_readiness.md", "RC12 Dataset Readiness")


def _write_pair(data: Dict[str, Any], out_json: Path, out_md: Path, title: str) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# {title}", ""]
    lines.extend(f"- {k}: {v}" for k, v in data.items() if not isinstance(v, list))
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

