#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.reporting.rc10_3_report_builder import build_report, write_report
from visionguard.readiness.validation_truthfulness import build_truthfulness_flags, write_truthfulness_flags


def main() -> int:
    args = parse_args()
    report = build_report(ROOT)
    write_report(report, ROOT / args.out_json, ROOT / args.out_md)
    write_truthfulness_flags(report["truthfulness"], ROOT / "reports/rc10_3/truthfulness_flags.json", ROOT / "reports/rc10_3/truthfulness_flags.md")
    print(f"RC10_3_STATUS_REPORT_DONE out_json={args.out_json} out_md={args.out_md}")
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="RC10.3 status report")
    p.add_argument("--out-md", default="reports/rc10_3/rc10_3_status_report.md")
    p.add_argument("--out-json", default="reports/rc10_3/rc10_3_status_report.json")
    return p.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
