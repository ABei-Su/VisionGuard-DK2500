#!/usr/bin/env python3
"""Evaluate V4 replay logs with no-label metrics. Does not compute precision/recall."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.eval.no_label_metrics import summarize_no_label_records
from visionguard.eval.report_writer import write_json_report, write_markdown_report


def main() -> int:
    parser = argparse.ArgumentParser(description="No-label V4 evaluation. Ground-truth metrics require manual labels.")
    parser.add_argument("--input", default="reports/replay_log.jsonl")
    parser.add_argument("--output-json", default="reports/v4_no_label_eval.json")
    parser.add_argument("--output-md", default="reports/v4_no_label_eval.md")
    args = parser.parse_args()
    records = _load_jsonl(_root(args.input))
    metrics = summarize_no_label_records(records).to_dict()
    metrics["limitation"] = "Ground-truth metrics require manual labels."
    json_path = write_json_report(_root(args.output_json), metrics)
    md_path = write_markdown_report(_root(args.output_md), "VisionGuard V4 No-Label Evaluation", metrics, note="Ground-truth metrics require manual labels.")
    print(f"NO_LABEL_EVAL_JSON={json_path}")
    print(f"NO_LABEL_EVAL_MD={md_path}")
    return 0


def _load_jsonl(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _root(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


if __name__ == "__main__":
    raise SystemExit(main())

