#!/usr/bin/env python3
"""Read-only RC12 device probe for cameras, serial ports, owners, and alerts."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.runtime.rc12_device_status import probe_devices, write_probe_report


def main() -> int:
    args = parse_args()
    data = probe_devices(include_lsof=not args.no_lsof)
    paths = write_probe_report(data, ROOT / args.output_dir)
    print(f"RC12_DEVICE_PROBE_JSON={paths['json']}")
    print(f"RC12_DEVICE_PROBE_MD={paths['md']}")
    if args.print_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VisionGuard RC12 read-only device probe")
    p.add_argument("--output-dir", default="reports/device_probe")
    p.add_argument("--no-lsof", action="store_true")
    p.add_argument("--print-json", action="store_true")
    return p.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
