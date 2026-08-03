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

def check(root: Path | str = ROOT) -> Dict[str, Any]:
    root = Path(root)
    sessions = sorted((root / "datasets" / "visionguard" / "sessions").glob("*")) if (root / "datasets" / "visionguard" / "sessions").exists() else []
    demos = sorted((root / "datasets" / "visionguard" / "demo_sessions").glob("*")) if (root / "datasets" / "visionguard" / "demo_sessions").exists() else []
    accepted = rejected = unreviewed = 0
    labels_files = []
    for sess in sessions:
        lf = sess / "metadata" / "labels_review.csv"
        if lf.exists():
            labels_files.append(str(lf))
            with lf.open(newline="", encoding="utf-8", errors="ignore") as f:
                for row in csv.DictReader(f):
                    st = (row.get("human_status") or "unreviewed").lower()
                    if st == "accepted": accepted += 1
                    elif st == "rejected": rejected += 1
                    else: unreviewed += 1
    frames = sum(1 for s in sessions if (s / "metadata" / "frames.csv").exists())
    detections = sum(1 for s in sessions if (s / "metadata" / "detections.csv").exists())
    return {
        "real_dataset_sessions_count": len(sessions),
        "demo_dataset_sessions_count": len(demos),
        "sessions_with_frames": frames,
        "sessions_with_detections": detections,
        "labels_review_files": labels_files,
        "pseudo_labels_available": detections > 0,
        "manual_ground_truth_available": accepted > 0,
        "accepted_labels_count": accepted,
        "rejected_labels_count": rejected,
        "unreviewed_labels_count": unreviewed,
        "demo_sessions_are_not_ground_truth": True,
        "status": "READY_FOR_REVIEW" if sessions else "NO_REAL_DATASET",
    }

def write(data: Dict[str, Any], out_root: Path) -> None:
    write_report(data, out_root / "dataset_readiness.json", out_root / "dataset_readiness.md", "RC11 Dataset Readiness")
