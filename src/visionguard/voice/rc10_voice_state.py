"""RC10 read-only voice module status helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from visionguard.voice.usb_voice_probe import DEFAULT_VOICE_BY_ID, probe_voice_usb


def read_voice_status(port: str = DEFAULT_VOICE_BY_ID, seconds: float = 5.0) -> Dict[str, Any]:
    result = probe_voice_usb(seconds=seconds, candidate=port)
    readable = result.readable_baud.get(port, []) if port else []
    present = port in result.candidate_ports
    previews = {k: v for k, v in result.previews.items() if k.startswith(port)}
    protocol_confirmed = False
    return {
        "usb_present": bool(present),
        "candidate_port": port,
        "candidate_ports": result.candidate_ports,
        "readable_baud": readable,
        "previews": previews,
        "protocol_confirmed": protocol_confirmed,
        "read_only": True,
        "commands_sent": False,
        "status": "VOICE_USB_READ_ONLY_PROTOCOL_UNKNOWN" if present else "VOICE_USB_NOT_FOUND",
        "warning": result.warning,
    }


def write_voice_status(status: Dict[str, Any], json_path: str | Path, md_path: str | Path) -> None:
    jp = Path(json_path)
    mp = Path(md_path)
    jp.parent.mkdir(parents=True, exist_ok=True)
    mp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")
    md = [
        "# RC10 Voice Module Status",
        "",
        f"- USB present: `{status.get('usb_present')}`",
        f"- Candidate port: `{status.get('candidate_port')}`",
        f"- Readable baud: `{status.get('readable_baud')}`",
        f"- Protocol confirmed: `{status.get('protocol_confirmed')}`",
        f"- Read only: `{status.get('read_only')}`",
        f"- Commands sent: `{status.get('commands_sent')}`",
        "",
        "USB physical presence does not mean protocol confirmation. RC10 does not send voice commands.",
    ]
    mp.write_text("\n".join(md) + "\n", encoding="utf-8")
