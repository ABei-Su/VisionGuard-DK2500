#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.readiness.rc12_readiness_matrix import build, write
from visionguard.web.rc12_state import voice_snapshot


def main() -> int:
    p = argparse.ArgumentParser(description="Generate RC12 readiness matrix")
    p.add_argument("--out-root", default="reports/rc12")
    args = p.parse_args()
    data = build(ROOT, voice=voice_snapshot())
    out_root = ROOT / args.out_root
    write(data, out_root)
    print("RC12_READINESS_MATRIX_PASS")
    print(f"field={data['field']['status']} annotation={data['annotation']['reason']} training={data['training']['reason']} eval={data['eval']['reason']} voice=READ_ONLY")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

