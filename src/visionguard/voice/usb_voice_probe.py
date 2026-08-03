from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import serial  # type: ignore
    from serial.tools import list_ports  # type: ignore
except Exception:  # pragma: no cover
    serial = None  # type: ignore
    list_ports = None  # type: ignore


DEFAULT_VOICE_BY_ID = "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"
BAUDS = [9600, 115200, 230400, 460800, 921600]


@dataclass
class VoiceProbeResult:
    candidate_ports: list[str] = field(default_factory=list)
    readable_baud: dict[str, list[int]] = field(default_factory=dict)
    previews: dict[str, str] = field(default_factory=dict)
    read_only: bool = True
    commands_sent: bool = False
    warning: str = "read_only_probe_no_control"

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def candidate_serial_ports() -> list[str]:
    ports = set()
    by_id = Path("/dev/serial/by-id")
    if by_id.exists():
        for p in by_id.iterdir():
            # RC9 only probes the voice-module candidate. Do not read H30/G60
            # USB_Single_Serial ports or LiDAR CP2102 ports here.
            if "USB_Serial-if00-port0" in p.name:
                ports.add(str(p))
    if DEFAULT_VOICE_BY_ID and Path(DEFAULT_VOICE_BY_ID).exists():
        ports.add(DEFAULT_VOICE_BY_ID)
    return sorted(ports)


def probe_voice_usb(seconds: float = 5.0, bauds: list[int] | None = None, candidate: str = DEFAULT_VOICE_BY_ID) -> VoiceProbeResult:
    result = VoiceProbeResult()
    if serial is None:
        result.warning = "pyserial_unavailable_read_only_probe_not_run"
        return result
    ports = candidate_serial_ports()
    if candidate and candidate not in ports:
        ports.insert(0, candidate)
    result.candidate_ports = ports
    deadline = time.time() + max(0.1, float(seconds))
    for port in ports:
        result.readable_baud.setdefault(port, [])
        for baud in bauds or BAUDS:
            if time.time() >= deadline:
                return result
            try:
                ser = serial.Serial(port, int(baud), timeout=0.25, write_timeout=0)
            except Exception:
                continue
            try:
                # Read-only: no write, no configuration, no unknown protocol command.
                raw = ser.read(96)
                if raw:
                    result.readable_baud[port].append(int(baud))
                    result.previews[f"{port}@{baud}"] = _preview(raw)
            except Exception as exc:
                result.previews[f"{port}@{baud}"] = f"read_error:{exc}"
            finally:
                try:
                    ser.close()
                except Exception:
                    pass
    return result


def _preview(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="replace")
    text = "".join(ch if 32 <= ord(ch) < 127 else "." for ch in text)
    return text[:96]
