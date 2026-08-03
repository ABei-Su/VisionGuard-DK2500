#!/usr/bin/env python3
"""RC10 AI voice module read-only bridge."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.voice.rc10_voice_state import read_voice_status, write_voice_status
from visionguard.voice.usb_voice_probe import DEFAULT_VOICE_BY_ID


def main() -> int:
    parser = argparse.ArgumentParser(description="VisionGuard RC10 voice read-only bridge")
    parser.add_argument("--port", default=DEFAULT_VOICE_BY_ID)
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--read-only", action="store_true", default=True)
    parser.add_argument("--out-json", default="reports/rc10/voice_module_status.json")
    parser.add_argument("--out-md", default="reports/rc10/voice_module_status.md")
    args = parser.parse_args()

    status = read_voice_status(args.port, args.seconds)
    write_voice_status(status, ROOT / args.out_json, ROOT / args.out_md)
    log_path = ROOT / "logs/rc10/voice_readonly_bridge.txt"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(str(status) + "\n", encoding="utf-8")
    print(
        "RC10_VOICE_READONLY_PASS "
        f"usb_present={status['usb_present']} candidate_port={status['candidate_port']} "
        f"readable_baud={status['readable_baud']} protocol_confirmed={status['protocol_confirmed']} "
        "read_only=True commands_sent=False"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
