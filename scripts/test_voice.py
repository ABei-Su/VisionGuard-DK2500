#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.config import load_config, setup_logging
from visionguard.voice.voice_module import VoiceModule

LOGGER = logging.getLogger("test_voice")

SCENARIO_COMMANDS = {
    "default": ["none", "stop", "left", "right", "rear", "quiet", "demo"],
    "navigation": ["left", "right", "rear", "none"],
    "safety": ["stop", "quiet", "demo", "none"],
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Test voice command module mock/real shell.")
    parser.add_argument("--mode", choices=("mock", "real"), default=None)
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--port", default=None)
    parser.add_argument("--baud", type=int, default=None)
    parser.add_argument("--frames", type=int, default=None)
    parser.add_argument("--samples", type=int, default=None, help="Compatibility alias for --frames")
    parser.add_argument("--scenario", choices=tuple(SCENARIO_COMMANDS), default="default")
    args = parser.parse_args()

    config = load_config()
    setup_logging(config)
    voice_cfg = dict(config.get("voice", {}))
    mode = args.mode or ("mock" if args.mock else "real" if args.real else str(voice_cfg.get("mode", "mock")))
    voice_cfg["mode"] = mode
    voice_cfg["commands"] = SCENARIO_COMMANDS[args.scenario]
    if args.port:
        voice_cfg["port"] = args.port
    if args.baud:
        voice_cfg["baudrate"] = args.baud
    frames = args.frames if args.frames is not None else args.samples if args.samples is not None else 20

    LOGGER.info("Voice test mode=%s interface=%s port=%s baud=%s scenario=%s", mode, voice_cfg.get("interface", "uart"), voice_cfg.get("port"), voice_cfg.get("baudrate"), args.scenario)
    voice = VoiceModule(voice_cfg, mock=mode == "mock")
    voice.open()
    try:
        for index in range(max(1, frames)):
            command = voice.read()
            LOGGER.info("frame=%d mode=%s command=%s confidence=%.2f", index, mode, command.command, command.confidence)
            time.sleep(0.25)
    finally:
        voice.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
