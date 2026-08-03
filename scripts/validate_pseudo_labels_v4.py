#!/usr/bin/env python3
"""Validate VisionGuard V4 pseudo-label outputs."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.rc1.reporting import write_json, write_markdown


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate pseudo_v4, pseudo_v4_filtered, and yolo_pseudo_v4 outputs.")
    parser.add_argument("--input", default="dataset/pseudo_v4")
    parser.add_argument("--filtered-input", default="dataset/pseudo_v4_filtered")
    parser.add_argument("--yolo-input", default="dataset/yolo_pseudo_v4")
    parser.add_argument("--allow-empty", action="store_true")
    parser.add_argument("--output-json", default="reports/pseudo_label_validation.json")
    parser.add_argument("--output-md", default="reports/pseudo_label_validation.md")
    args = parser.parse_args()

    pseudo_root = _root(args.input)
    filtered_root = _root(args.filtered_input)
    yolo_root = _root(args.yolo_input)
    pseudo_stats = _scan_pseudo(pseudo_root)
    filtered_stats = _scan_pseudo(filtered_root)
    yolo_stats = _scan_yolo(yolo_root)
    ok = pseudo_root.exists() or args.allow_empty
    note = ""
    if pseudo_stats["accepted"] == 0:
        note = "No accepted riding-safety objects in current smoke dataset."
    payload = {
        "status": "PASS" if ok else "FAIL",
        "pseudo_root": str(pseudo_root),
        "filtered_root": str(filtered_root),
        "yolo_root": str(yolo_root),
        "pseudo": pseudo_stats,
        "filtered": filtered_stats,
        "yolo": yolo_stats,
        "note": note,
        "warning": "Pseudo labels are not manual ground truth.",
    }
    write_json(args.output_json, payload)
    write_markdown(
        args.output_md,
        "V4 Pseudo Label Validation",
        [
            ("Status", payload["status"]),
            ("Pseudo Labels", _stats_text(pseudo_stats)),
            ("Filtered Labels", _stats_text(filtered_stats)),
            ("YOLO Dataset", _stats_text(yolo_stats)),
            ("Note", note or "Accepted pseudo labels are present."),
            ("Truthfulness", "Pseudo labels are automatically generated and may contain errors."),
        ],
    )
    print(f"PSEUDO_VALIDATION={payload['status']}")
    print(f"ACCEPTED={pseudo_stats['accepted']} BLOCKED={pseudo_stats['blocked']} YOLO_EMPTY_LABELS={yolo_stats['empty_label_files']}")
    return 0 if ok else 1


def _root(path: str) -> Path:
    value = Path(path)
    return value if value.is_absolute() else ROOT / value


def _scan_pseudo(root: Path) -> dict[str, Any]:
    accepted = rejected = blocked = 0
    per_class: Counter[str] = Counter()
    per_camera: Counter[str] = Counter()
    report_count = 0
    if root.exists():
        for report in root.glob("*/pseudo_report.json"):
            report_count += 1
            try:
                stats = json.loads(report.read_text(encoding="utf-8")).get("stats", {})
            except Exception:
                stats = {}
            accepted += int(stats.get("accepted", 0) or 0)
            rejected += int(stats.get("rejected", 0) or 0)
            blocked += int(stats.get("blocked", 0) or 0)
        for item in root.glob("*/pseudo_json/*/*.json"):
            try:
                data = json.loads(item.read_text(encoding="utf-8"))
            except Exception:
                continue
            camera = str(data.get("camera") or item.parent.name)
            for label in data.get("labels", []) or []:
                per_camera[camera] += 1
                per_class[str(label.get("class_name", "unknown"))] += 1
    return {
        "sessions": report_count,
        "accepted": accepted,
        "rejected": rejected,
        "blocked": blocked,
        "per_class": dict(per_class),
        "per_camera": dict(per_camera),
    }


def _scan_yolo(root: Path) -> dict[str, Any]:
    label_files = list(root.glob("labels/**/*.txt")) if root.exists() else []
    empty = 0
    non_empty = 0
    for path in label_files:
        if path.read_text(encoding="utf-8").strip():
            non_empty += 1
        else:
            empty += 1
    return {
        "exists": root.exists(),
        "label_files": len(label_files),
        "empty_label_files": empty,
        "non_empty_label_files": non_empty,
        "data_yaml": (root / "data.yaml").exists(),
    }


def _stats_text(stats: dict[str, Any]) -> str:
    return "\n".join(f"- {key}: {value}" for key, value in stats.items())


if __name__ == "__main__":
    raise SystemExit(main())

