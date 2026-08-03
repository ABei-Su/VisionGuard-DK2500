from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def normalize_command_id(value: Any) -> str:
    """Return command IDs in 0x09 uppercase two-digit form."""
    if isinstance(value, str):
        text = value.strip()
        if text.lower().startswith("0x"):
            num = int(text, 16)
        else:
            num = int(text, 10)
    else:
        num = int(value)
    return f"0x{num & 0xFF:02X}"


def parse_aa55_frame(data: bytes) -> list[dict[str, Any]]:
    """Parse observed AA 55 <type> <id> FB 5-byte frames from USB samples."""
    out: list[dict[str, Any]] = []
    raw = bytes(data or b"")
    for idx in range(0, max(0, len(raw) - 4)):
        chunk = raw[idx : idx + 5]
        if len(chunk) == 5 and chunk[0] == 0xAA and chunk[1] == 0x55 and chunk[4] == 0xFB:
            out.append(
                {
                    "observed_usb_format": "AA55_TYPE_ID_FB",
                    "offset": idx,
                    "frame_hex": chunk.hex(" ").upper(),
                    "type": normalize_command_id(chunk[2]),
                    "command_id": normalize_command_id(chunk[3]),
                    "protocol_confirmed_by_observation": True,
                }
            )
    return out


def parse_single_byte_id(data: bytes) -> list[dict[str, Any]]:
    """Parse data that appears to be one-byte command IDs."""
    raw = bytes(data or b"")
    if len(raw) != 1:
        return []
    decoded = decode_result_id(raw[0])
    decoded.update({"observed_usb_format": "single_byte_id", "raw_hex": raw.hex(" ").upper()})
    return [decoded]


def parse_ascii_voice_line(line: str) -> dict[str, Any]:
    text = str(line or "").strip()
    return {
        "observed_usb_format": "ascii_text",
        "text": text,
        "protocol_confirmed_by_observation": bool(text),
    }


def decode_result_id(value: int) -> dict[str, Any]:
    value_i = int(value) & 0xFF
    if value_i == 0:
        return {"kind": "no_command", "command_id": "0x00", "recognized": False}
    return {"kind": "command_id", "command_id": normalize_command_id(value_i), "recognized": True}


def load_ai_voice_profile(path: str | Path = "configs/ai_voice_profile.json") -> dict[str, Any]:
    p = Path(path)
    if not p.is_absolute():
        p = Path.cwd() / p
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def keyword_for_id(command_id: str, profile: dict[str, Any]) -> dict[str, Any]:
    cid = normalize_command_id(command_id)
    keywords = profile.get("keywords") or {}
    item = keywords.get(cid) or keywords.get(cid.lower()) or {}
    if not isinstance(item, dict):
        item = {}
    return {
        "command_id": cid,
        "keyword": item.get("keyword", "unknown_command"),
        "action": item.get("action", "unknown_command"),
        "safety": item.get("safety", "UNKNOWN"),
        "initial_enable": bool(item.get("initial_enable", False)),
        "known": bool(item),
    }


def is_safe_initial_action(mapping: dict[str, Any]) -> bool:
    return bool(mapping.get("safety") == "SAFE_UI" and mapping.get("initial_enable") is True)
