#!/usr/bin/env python3
"""Probe USB voice module candidates without implementing voice recognition."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.voice.usb_voice_probe import probe_voice_usb


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe Stage 4A USB voice module candidates.")
    parser.add_argument("--output-json", default="reports/voice_usb_stage4a.json")
    parser.add_argument("--output-md", default="reports/voice_usb_stage4a.md")
    args = parser.parse_args()
    status, details = probe_voice_usb()
    payload = {"status": status.to_dict(), "details": details, "stage": "Stage 4A", "protocol_implemented": False}
    json_path = _root(args.output_json)
    md_path = _root(args.output_md)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path.write_text(_markdown(payload), encoding="utf-8")
    print("VOICE_USB_STATUS=" + ("DETECTED" if status.connected else "UNKNOWN"))
    print("VOICE_PROTOCOL=" + status.protocol)
    print("VOICE_REPORT=" + str(json_path))
    return 0


def _root(path: str) -> Path:
    value = Path(path)
    return value if value.is_absolute() else ROOT / value


def _markdown(payload: dict) -> str:
    status = payload["status"]
    lines = [
        "# Stage 4A Voice USB Probe",
        "",
        f"Connected/candidate: **{status['connected']}**",
        "",
        f"Protocol: `{status['protocol']}`",
        "",
        f"Interface: `{status['interface_type']}`",
        "",
        f"Location hint: {status['location_hint']}",
        "",
        f"Note: {status['note']}",
        "",
        "This stage does not implement speech recognition or voice commands.",
        "",
        "## Candidates",
        "",
    ]
    for candidate in payload.get("details", {}).get("candidates", []):
        lines.append(f"- {candidate}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
