#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.voice.rc10_3_voice_probe import DEFAULT_VOICE_BY_ID, probe_voice_readonly, write_voice_report


def main() -> int:
    args = parse_args()
    if not args.read_only:
        print("RC10_3_VOICE_PROBE_REFUSED reason=read_only_required")
        return 2
    raw_log = ROOT / f"logs/rc10_3/voice_probe_raw_{time.strftime('%Y%m%d_%H%M%S')}.txt"
    result = probe_voice_readonly(args.port, args.seconds, raw_log=raw_log)
    write_voice_report(result, ROOT / args.out_json, ROOT / args.out_md)
    print(
        "RC10_3_VOICE_READONLY_DONE "
        f"candidate_present={result.candidate_present} readable_baud={result.readable_baud} "
        f"protocol_confirmed={result.protocol_confirmed} commands_sent={result.commands_sent} raw_log={raw_log}"
    )
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="RC10.3 voice USB read-only probe")
    p.add_argument("--port", default=DEFAULT_VOICE_BY_ID)
    p.add_argument("--seconds", type=float, default=5.0)
    p.add_argument("--read-only", action="store_true")
    p.add_argument("--out-json", default="reports/rc10_3/voice_module_status.json")
    p.add_argument("--out-md", default="reports/rc10_3/voice_module_status.md")
    return p.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
