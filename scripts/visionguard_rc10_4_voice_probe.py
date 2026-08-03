#!/usr/bin/env python3
"""RC10.4 AI voice USB read-only probe.

This script never writes bytes to the voice module.
"""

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
        print("RC10_4_VOICE_PROBE_REFUSED reason=read_only_flag_required commands_sent=False")
        return 2
    out = ROOT / "reports" / "rc10_4"
    log_dir = ROOT / "logs" / "rc10_4"
    out.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    raw = log_dir / f"voice_probe_raw_{time.strftime('%Y%m%d_%H%M%S')}.txt"
    result = probe_voice_readonly(args.port, seconds=args.seconds, raw_log=raw)
    write_voice_report(result, out / "voice_module_status.json", out / "voice_module_status.md")
    print(
        "RC10_4_VOICE_READONLY_DONE "
        f"candidate_present={result.candidate_present} "
        f"readable_baud={result.readable_baud} "
        f"protocol_confirmed={result.protocol_confirmed} "
        f"read_only={result.read_only} "
        f"commands_sent={result.commands_sent} "
        f"raw_log={raw}"
    )
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="RC10.4 read-only voice USB probe")
    p.add_argument("--port", default=DEFAULT_VOICE_BY_ID)
    p.add_argument("--seconds", type=float, default=5.0)
    p.add_argument("--read-only", action="store_true")
    return p.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
