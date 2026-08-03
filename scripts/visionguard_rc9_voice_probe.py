#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.voice.usb_voice_probe import BAUDS, DEFAULT_VOICE_BY_ID, probe_voice_usb


def main() -> int:
    args = parse_args()
    if not args.read_only:
        print("RC9_VOICE_PROBE_FAIL reason=read_only_required")
        return 2
    result = probe_voice_usb(seconds=args.seconds, bauds=BAUDS, candidate=args.candidate)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    log_path = ROOT / "logs" / "rc9" / f"voice_probe_{stamp}.txt"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(result.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    readable = {k: v for k, v in result.readable_baud.items() if v}
    print(
        "RC9_VOICE_PROBE_PASS "
        f"candidate_ports={result.candidate_ports} readable_baud={readable} "
        f"read_only={result.read_only} commands_sent={result.commands_sent} log_path={log_path} "
        "warning=read_only_probe_no_control"
    )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="RC9 AI voice USB read-only probe")
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--read-only", action="store_true")
    parser.add_argument("--candidate", default=DEFAULT_VOICE_BY_ID)
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
