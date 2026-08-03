#!/usr/bin/env python3
"""Safety selftest for WonderEcho / CI1302 voice mapping."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from visionguard.voice.ai_voice_mapper import map_voice_id_to_action
from visionguard.voice.ai_voice_protocol import load_ai_voice_profile, parse_aa55_frame


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    profile = load_ai_voice_profile(ROOT / "configs" / "ai_voice_profile.json")
    frames = parse_aa55_frame(bytes.fromhex("AA 55 00 09 FB AA 55 00 62 FB"))
    check([f["command_id"] for f in frames] == ["0x09", "0x62"], "AA55 frame parse failed")
    stop = map_voice_id_to_action("0x09", profile)
    yolo = map_voice_id_to_action("0x62", profile)
    forward = map_voice_id_to_action("0x01", profile)
    light = map_voice_id_to_action("0x12", profile)
    unknown = map_voice_id_to_action("0x99", profile)
    check(stop["keyword"] == "停止/停下" and stop["decision"] == "allowed_ui_only", "0x09 safety mapping failed")
    check(yolo["action"] == "page_yolo_openvino" and yolo["decision"] == "allowed_ui_only", "0x62 safety mapping failed")
    check(forward["decision"] == "log_only_blocked" and not forward["allowed"], "risky motion gate failed")
    check(light["decision"] == "log_only_blocked" and not light["allowed"], "risky output gate failed")
    check(unknown["decision"] == "unknown_command" and not unknown["allowed"], "unknown command gate failed")
    for item in (stop, yolo, forward, light, unknown):
        check(item["commands_sent"] is False, "commands_sent must stay false")
        check(item["control_enabled"] is False, "control_enabled must stay false")
        check(item["direct_alerts"] is False, "direct_alerts must stay false")
        check(item["direct_nano_arduino_control"] is False, "Nano/Arduino control must stay false")
    print(json.dumps({"status": "PASS", "commands_sent": False, "control_enabled": False, "direct_alerts": False, "direct_nano_arduino_control": False}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
