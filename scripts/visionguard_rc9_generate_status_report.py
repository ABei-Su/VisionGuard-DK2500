#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.reporting.rc9_report_builder import write_status_report


def main() -> int:
    args = parse_args()
    data = write_status_report(args.out_md, args.out_json)
    print(
        "RC9_STATUS_REPORT_PASS "
        f"out_md={args.out_md} out_json={args.out_json} "
        f"custom_model_trained={data['custom_model_trained']} manual_ground_truth={data['manual_ground_truth']} "
        f"map_precision_recall={data['map_precision_recall']} alerts_default={data['alerts_default']}"
    )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate RC9 status report")
    parser.add_argument("--out-md", default="reports/rc9/visionguard_rc9_status_report.md")
    parser.add_argument("--out-json", default="reports/rc9/visionguard_rc9_status_report.json")
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
