#!/usr/bin/env python3
"""RC10.4 readiness/truthfulness report generator."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.readiness.dataset_readiness import check_dataset_readiness, write_dataset_readiness
from visionguard.readiness.field_readiness import check_field_readiness, write_field_readiness
from visionguard.readiness.ml_readiness import check_ml_readiness, write_ml_readiness
from visionguard.readiness.validation_truthfulness import build_truthfulness_flags, write_truthfulness_flags
from visionguard.web.rc10_4_state import voice_snapshot


def main() -> int:
    out = ROOT / "reports" / "rc10_4"
    out.mkdir(parents=True, exist_ok=True)
    field = check_field_readiness(ROOT)
    dataset = check_dataset_readiness(ROOT)
    ml = check_ml_readiness(ROOT)
    voice = voice_snapshot()
    truth = build_truthfulness_flags(field, dataset, ml, voice)
    write_field_readiness(field, out / "field_readiness.json", out / "field_readiness.md")
    write_dataset_readiness(dataset, out / "dataset_readiness.json", out / "dataset_readiness.md")
    write_ml_readiness(ml, out / "ml_readiness.json", out / "ml_readiness.md")
    write_truthfulness_flags(truth, out / "truthfulness_flags.json", out / "truthfulness_flags.md")
    write_truthfulness_flags(truth, out / "readiness_summary.json", out / "readiness_summary.md")
    print(
        "RC10_4_READINESS_DONE "
        f"outdoor_g60_first_fix_verified={field.get('outdoor_g60_first_fix_verified')} "
        f"outdoor_lidar_open_field_verified={field.get('outdoor_lidar_open_field_verified')} "
        f"manual_ground_truth={dataset.get('manual_ground_truth_available')} "
        f"TRAINING_READY={ml.get('TRAINING_READY')} "
        f"MAP_AVAILABLE={ml.get('MAP_AVAILABLE')} "
        "status=TRUTHFUL_NOT_VERIFIED"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
