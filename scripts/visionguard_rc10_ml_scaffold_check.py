#!/usr/bin/env python3
"""RC10 ML readiness scaffold check.

This script does not train a model and does not calculate mAP. It only reports
whether the project has accepted manual labels and evaluation prerequisites.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.ml.rc10_eval_scaffold import check_eval_readiness
from visionguard.ml.rc10_training_scaffold import check_training_readiness


def main() -> int:
    parser = argparse.ArgumentParser(description="VisionGuard RC10 ML scaffold readiness check")
    parser.add_argument("--datasets-root", default="datasets/visionguard")
    parser.add_argument("--out-md", default="reports/rc10/ml_readiness_report.md")
    parser.add_argument("--out-json", default="reports/rc10/ml_readiness_report.json")
    args = parser.parse_args()

    training = check_training_readiness(ROOT / args.datasets_root)
    eval_state = check_eval_readiness(ROOT / args.datasets_root)
    report = {
        **training,
        **eval_state,
        "custom_model_trained": False,
        "training_executed": False,
        "map_precision_recall_verified": False,
    }

    out_json = ROOT / args.out_json
    out_md = ROOT / args.out_md
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    out_md.write_text(_markdown(report), encoding="utf-8")
    print(
        "RC10_ML_SCAFFOLD_PASS "
        f"TRAINING_READY={report['TRAINING_READY']} custom_model_trained=False "
        f"MAP_AVAILABLE={report['MAP_AVAILABLE']} precision_recall_available={report['precision_recall_available']} "
        f"reason={report['reason']} out_md={args.out_md} out_json={args.out_json}"
    )
    return 0


def _markdown(report: dict) -> str:
    lines = [
        "# RC10 ML Readiness Report",
        "",
        f"- TRAINING_READY: `{report['TRAINING_READY']}`",
        f"- Reason: `{report['reason']}`",
        f"- Accepted human labels: `{report['accepted_human_labels']}`",
        f"- Pseudo/unreviewed labels: `{report['pseudo_or_unreviewed_labels']}`",
        "- custom_model_trained: `False`",
        f"- MAP_AVAILABLE: `{report['MAP_AVAILABLE']}`",
        f"- precision_recall_available: `{report['precision_recall_available']}`",
        "",
        "This scaffold does not train a model and does not verify mAP/precision/recall.",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
