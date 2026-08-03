"""RC10.3 voice USB read-only probe.

This module never writes bytes to the voice module. It only opens candidate
serial ports for read-only sampling and reports protocol readiness.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict

try:
    import serial  # type: ignore
except Exception:  # pragma: no cover
    serial = None  # type: ignore

DEFAULT_VOICE_BY_ID = "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"
BAUDS = [9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600]


@dataclass
class RC103VoiceProbe:
    candidate_port: str = DEFAULT_VOICE_BY_ID
    candidate_present: bool = False
    readable_baud: list[int] = field(default_factory=list)
    ascii_preview: dict[str, str] = field(default_factory=dict)
    hex_preview: dict[str, str] = field(default_factory=dict)
    bytes_count: dict[str, int] = field(default_factory=dict)
    lines_count: dict[str, int] = field(default_factory=dict)
    possible_frame_headers: dict[str, list[str]] = field(default_factory=dict)
    stable_output_detected: bool = False
    protocol_confirmed: bool = False
    read_only: bool = True
    commands_sent: bool = False
    control_enabled: bool = False
    alert_output_enabled: bool = False
    status: str = "USB_PRESENT_PROTOCOL_UNKNOWN"

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__.copy()


def probe_voice_readonly(port: str = DEFAULT_VOICE_BY_ID, seconds: float = 5.0, bauds: list[int] | None = None, raw_log: str | Path | None = None) -> RC103VoiceProbe:
    result = RC103VoiceProbe(candidate_port=port)
    result.candidate_present = Path(port).exists()
    if not result.candidate_present:
        result.status = "USB_CANDIDATE_NOT_FOUND"
        return result
    if serial is None:
        result.status = "PYSERIAL_UNAVAILABLE"
        return result
    deadline = time.time() + max(0.1, float(seconds))
    raw_lines: list[str] = []
    for baud in bauds or BAUDS:
        if time.time() >= deadline:
            break
        key = f"{port}@{baud}"
        try:
            ser = serial.Serial(port, int(baud), timeout=0.25, write_timeout=0)
        except Exception as exc:
            raw_lines.append(f"{key} open_error={exc}")
            continue
        try:
            # Read-only: no write, no query, no init bytes.
            raw = ser.read(192)
        except Exception as exc:
            raw_lines.append(f"{key} read_error={exc}")
            raw = b""
        finally:
            try:
                ser.close()
            except Exception:
                pass
        result.bytes_count[key] = len(raw)
        result.lines_count[key] = raw.count(b"\n")
        result.ascii_preview[key] = ascii_preview(raw)
        result.hex_preview[key] = raw[:64].hex(" ")
        headers = detect_headers(raw)
        result.possible_frame_headers[key] = headers
        line_count = raw.count(b'\n')
        raw_lines.append(f"{key} bytes={len(raw)} lines={line_count} ascii={result.ascii_preview[key]!r} hex={result.hex_preview[key]}")
        if raw:
            result.readable_baud.append(int(baud))
            if len(raw) >= 8:
                result.stable_output_detected = True
    if not result.readable_baud:
        result.status = "USB_PRESENT_PROTOCOL_UNKNOWN"
    else:
        result.status = "USB_READABLE_PROTOCOL_UNCONFIRMED"
    if raw_log:
        p = Path(raw_log)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(raw_lines) + "\n", encoding="utf-8")
    return result


def write_voice_report(result: RC103VoiceProbe, out_json: str | Path, out_md: str | Path) -> None:
    jp, mp = Path(out_json), Path(out_md)
    jp.parent.mkdir(parents=True, exist_ok=True)
    mp.parent.mkdir(parents=True, exist_ok=True)
    data = result.to_dict()
    jp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    mp.write_text(
        "\n".join(
            [
                "# RC10.3 Voice USB Read-only Probe",
                "",
                f"- Candidate present: `{data['candidate_present']}`",
                f"- Candidate port: `{data['candidate_port']}`",
                f"- Readable baud: `{data['readable_baud']}`",
                f"- Stable output detected: `{data['stable_output_detected']}`",
                f"- Protocol confirmed: `{data['protocol_confirmed']}`",
                f"- Read only: `{data['read_only']}`",
                f"- Commands sent: `{data['commands_sent']}`",
                f"- Control enabled: `{data['control_enabled']}`",
                f"- Alert output enabled: `{data['alert_output_enabled']}`",
                "",
                "USB presence is not protocol confirmation. RC10.3 sends no bytes.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def ascii_preview(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="replace")
    return "".join(ch if 32 <= ord(ch) < 127 else "." for ch in text)[:160]


def detect_headers(raw: bytes) -> list[str]:
    out = []
    if raw.startswith(b"\x55\xaa"):
        out.append("55aa")
    if raw.startswith(b"\xaa\x55"):
        out.append("aa55")
    if raw.startswith(b"$"):
        out.append("ascii_dollar")
    return out
