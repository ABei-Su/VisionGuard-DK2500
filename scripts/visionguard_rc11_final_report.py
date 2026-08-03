#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from visionguard.reporting.rc11_final_report_builder import build, write
def main() -> int:
    p=argparse.ArgumentParser(description="RC11 final report")
    p.add_argument("--out-md", default="reports/rc11/rc11_final_report.md")
    p.add_argument("--out-json", default="reports/rc11/rc11_final_report.json")
    a=p.parse_args()
    report=build(ROOT)
    write(report, ROOT/a.out_json, ROOT/a.out_md)
    print(f"RC11_FINAL_REPORT_DONE out_json={a.out_json} out_md={a.out_md}")
    return 0
if __name__=="__main__": raise SystemExit(main())
