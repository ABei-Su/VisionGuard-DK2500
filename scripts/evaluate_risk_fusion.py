#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.eval.risk_replay import load_jsonl, summarize_records


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate VisionGuard replay risk logs.")
    parser.add_argument("--log", default="reports/visionguard_replay.jsonl")
    parser.add_argument("--ground-truth", default="")
    parser.add_argument("--output-json", default="reports/risk_eval_summary.json")
    parser.add_argument("--output-md", default="reports/risk_eval_summary.md")
    args = parser.parse_args()

    rows = load_jsonl(_root(args.log))
    summary = summarize_records(rows)
    metrics = {
        "total_frames": summary.total_frames,
        "status_counts": summary.status_counts,
        "high_risk_object_count": summary.high_risk_object_count,
        "blocked_class_count": summary.blocked_class_count,
        "average_lidar_distance_mm": summary.average_lidar_distance_mm,
        "average_yolo_fps": summary.average_yolo_fps,
    }
    if args.ground_truth:
        metrics.update(_ground_truth_metrics(rows, _root(args.ground_truth)))
    else:
        metrics["ground_truth"] = "not provided; summary only"

    out_json = _root(args.output_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    out_md = _root(args.output_md)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(_markdown(metrics), encoding="utf-8")
    print(f"EVAL_JSON={out_json}")
    print(f"EVAL_MD={out_md}")
    return 0


def _ground_truth_metrics(rows: list[dict], gt_path: Path) -> dict[str, object]:
    truth = json.loads(gt_path.read_text(encoding="utf-8"))
    labels = truth.get("frames", truth)
    tp = fp = fn = 0
    for row in rows:
        frame = str(row.get("frame"))
        predicted = str(row.get("status")) in {"WARNING", "DANGER"}
        actual = bool(labels.get(frame, {}).get("risk", False)) if isinstance(labels, dict) else False
        if predicted and actual:
            tp += 1
        elif predicted and not actual:
            fp += 1
        elif actual and not predicted:
            fn += 1
    precision = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    return {"true_positive": tp, "false_positive": fp, "false_negative": fn, "precision": precision, "recall": recall}


def _markdown(metrics: dict[str, object]) -> str:
    lines = ["# VisionGuard Risk Fusion Evaluation", ""]
    for key, value in metrics.items():
        lines.append(f"- `{key}`: {value}")
    return "\n".join(lines) + "\n"


def _root(path: str | Path) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


if __name__ == "__main__":
    raise SystemExit(main())

