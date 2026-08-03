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

def check(dataset: Dict[str, Any] | None = None) -> Dict[str, Any]:
    dataset = dataset or {}
    accepted = int(dataset.get("accepted_labels_count") or 0)
    return {
        "annotation_ready": accepted > 0,
        "manual_ground_truth": accepted > 0,
        "accepted_labels_count": accepted,
        "rejected_labels_count": int(dataset.get("rejected_labels_count") or 0),
        "unreviewed_labels_count": int(dataset.get("unreviewed_labels_count") or 0),
        "reviewer_required": True,
        "reason": "READY" if accepted > 0 else "NO_ACCEPTED_HUMAN_LABELS",
    }

def write(data: Dict[str, Any], out_root: Path) -> None:
    write_report(data, out_root / "annotation_readiness.json", out_root / "annotation_readiness.md", "RC11 Annotation Readiness")
