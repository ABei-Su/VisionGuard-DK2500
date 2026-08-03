#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.voice.rc12_voice_workbench import DEFAULT_VOICE_BY_ID, run_workbench, write_workbench


def main() -> int:
    p = argparse.ArgumentParser(description="RC12 voice USB read-only workbench")
    p.add_argument("--port", default=DEFAULT_VOICE_BY_ID)
    p.add_argument("--seconds", type=float, default=5.0)
    p.add_argument("--read-only", action="store_true")
    p.add_argument("--out-json", default="reports/rc12/voice_workbench.json")
    p.add_argument("--out-md", default="reports/rc12/voice_workbench.md")
    args = p.parse_args()
    if not args.read_only:
        print("RC12_VOICE_WORKBENCH_FAIL reason=read_only_required")
        return 2
    data = run_workbench(port=args.port, seconds=args.seconds, read_only=True, root=ROOT)
    write_workbench(data, ROOT / args.out_json, ROOT / args.out_md)
    print("RC12_VOICE_WORKBENCH_PASS read_only=True commands_sent=False")
    print(f"candidate_present={data['candidate_present']} readable_baud={data['readable_baud']} protocol_confirmed={data['protocol_confirmed']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

