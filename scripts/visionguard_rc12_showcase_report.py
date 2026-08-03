#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.reporting.rc12_showcase_report_builder import build, write


def main() -> int:
    p = argparse.ArgumentParser(description="Build RC12 showcase report")
    p.add_argument("--out-md", default="reports/rc12/rc12_showcase_report.md")
    p.add_argument("--out-json", default="reports/rc12/rc12_showcase_report.json")
    args = p.parse_args()
    report = build(ROOT)
    write(report, ROOT / args.out_json, ROOT / args.out_md)
    print(f"RC12_SHOWCASE_REPORT_PASS md={ROOT / args.out_md} json={ROOT / args.out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

