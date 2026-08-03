#!/usr/bin/env python3
"""Generate a synthetic RC10 demo dataset."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.demo.rc10_demo_state import SCENARIOS
from visionguard.demo.rc10_synthetic_dataset import generate_demo_dataset


def main() -> int:
    parser = argparse.ArgumentParser(description="VisionGuard RC10 synthetic demo dataset generator")
    parser.add_argument("--scenario", choices=SCENARIOS, default="fusion_danger_demo")
    parser.add_argument("--seconds", type=float, default=20.0)
    parser.add_argument("--out-root", default="datasets/visionguard/demo_sessions")
    args = parser.parse_args()

    result = generate_demo_dataset(args.scenario, args.seconds, ROOT / args.out_root)
    print(
        "RC10_DEMO_DATASET_PASS "
        f"session_path={result['session_path']} scenario={result['scenario']} samples={result['samples']} "
        "demo_mode=True simulated_data=True not_real_world_validation=True"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
