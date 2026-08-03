#!/usr/bin/env python3
"""RC10.2 read-only voice USB probe.

No bytes are written to the voice module. This script only reads candidate
serial devices and writes status reports.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.voice.rc10_voice_state import read_voice_status, write_voice_status
from visionguard.voice.usb_voice_probe import DEFAULT_VOICE_BY_ID


def main() -> int:
    args = parse_args()
    if not args.read_only:
        print("RC10_2_VOICE_PROBE_REFUSED reason=read_only_required")
        return 2
    status = read_voice_status(args.port, seconds=args.seconds)
    write_voice_status(status, ROOT / args.out_json, ROOT / args.out_md)
    print(
        "RC10_2_VOICE_READONLY_DONE "
        f"usb_present={status.get('usb_present')} candidate_port={status.get('candidate_port')} "
        f"readable_baud={status.get('readable_baud')} protocol_confirmed={status.get('protocol_confirmed')} "
        f"read_only={status.get('read_only')} commands_sent={status.get('commands_sent')} "
        f"out_json={args.out_json} out_md={args.out_md}"
    )
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VisionGuard RC10.2 voice read-only probe")
    p.add_argument("--port", default=DEFAULT_VOICE_BY_ID)
    p.add_argument("--seconds", type=float, default=5.0)
    p.add_argument("--read-only", action="store_true")
    p.add_argument("--out-json", default="reports/rc10_2/voice_module_status.json")
    p.add_argument("--out-md", default="reports/rc10_2/voice_module_status.md")
    return p.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
