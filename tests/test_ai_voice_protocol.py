#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from visionguard.voice.ai_voice_mapper import map_voice_id_to_action
from visionguard.voice.ai_voice_protocol import (
    decode_result_id,
    load_ai_voice_profile,
    normalize_command_id,
    parse_aa55_frame,
    parse_single_byte_id,
)


def main() -> int:
    profile = load_ai_voice_profile(ROOT / "configs" / "ai_voice_profile.json")
    assert normalize_command_id(9) == "0x09"
    assert normalize_command_id("0x62") == "0x62"
    frames = parse_aa55_frame(bytes.fromhex("AA 55 00 09 FB AA 55 00 62 FB"))
    assert [f["command_id"] for f in frames] == ["0x09", "0x62"]
    assert parse_single_byte_id(b"\x09")[0]["command_id"] == "0x09"
    assert decode_result_id(0)["kind"] == "no_command"
    stop = map_voice_id_to_action("0x09", profile)
    assert stop["keyword"] == "停止/停下"
    assert stop["decision"] == "allowed_ui_only"
    face = map_voice_id_to_action("0x62", profile)
    assert face["action"] == "page_yolo_openvino"
    assert face["decision"] == "allowed_ui_only"
    forward = map_voice_id_to_action("0x01", profile)
    assert forward["decision"] == "log_only_blocked"
    assert forward["allowed"] is False
    light = map_voice_id_to_action("0x12", profile)
    assert light["decision"] == "log_only_blocked"
    unknown = map_voice_id_to_action("0x99", profile)
    assert unknown["decision"] == "unknown_command"
    for item in (stop, face, forward, light, unknown):
        assert item["commands_sent"] is False
        assert item["control_enabled"] is False
        assert item["direct_alerts"] is False
        assert item["direct_nano_arduino_control"] is False
    print("AI voice protocol tests PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
