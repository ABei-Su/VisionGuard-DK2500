#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.readiness.field_readiness import check_field_readiness, write_field_readiness


def main() -> int:
    report = check_field_readiness(ROOT)
    write_field_readiness(report, ROOT / "reports/rc10_3/field_readiness.json", ROOT / "reports/rc10_3/field_readiness.md")
    print(
        "RC10_3_FIELD_READINESS_DONE "
        f"outdoor_g60_first_fix_verified={report['outdoor_g60_first_fix_verified']} "
        f"outdoor_lidar_open_field_verified={report['outdoor_lidar_open_field_verified']} status={report['status']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
