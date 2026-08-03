#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.readiness.dataset_readiness import check_dataset_readiness, write_dataset_readiness


def main() -> int:
    report = check_dataset_readiness(ROOT / "datasets/visionguard")
    write_dataset_readiness(report, ROOT / "reports/rc10_3/dataset_readiness.json", ROOT / "reports/rc10_3/dataset_readiness.md")
    print(
        "RC10_3_DATASET_READINESS_DONE "
        f"real_sessions={report['real_dataset_sessions_count']} demo_sessions={report['demo_dataset_sessions_count']} "
        f"manual_ground_truth_available={report['manual_ground_truth_available']} accepted_labels={report['accepted_labels_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
