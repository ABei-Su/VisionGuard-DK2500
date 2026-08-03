#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.readiness.ml_readiness import check_ml_readiness, write_ml_readiness


def main() -> int:
    report = check_ml_readiness(ROOT / "datasets/visionguard")
    write_ml_readiness(report, ROOT / "reports/rc10_3/ml_readiness.json", ROOT / "reports/rc10_3/ml_readiness.md")
    print(
        "RC10_3_ML_READINESS_DONE "
        f"TRAINING_READY={report['TRAINING_READY']} custom_model_trained={report['custom_model_trained']} "
        f"MAP_AVAILABLE={report['MAP_AVAILABLE']} precision_recall_available={report['precision_recall_available']} reason={report['reason']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
