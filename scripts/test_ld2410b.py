#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import argparse
import logging
import time

from visionguard.config import load_config, setup_logging
from visionguard.radar.ld2410b import LD2410B


LOGGER = logging.getLogger("test_ld2410b")


def main() -> int:
    parser = argparse.ArgumentParser(description="Test LD2410B radar in mock or real mode.")
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--samples", type=int, default=30)
    args = parser.parse_args()
    config = load_config()
    setup_logging(config)
    mock = True if args.mock else False if args.real else config["radar"].get("mode", "mock") == "mock"
    radar = LD2410B(config["radar"], mock=mock)
    radar.open()
    try:
        for index in range(args.samples):
            data = radar.read()
            LOGGER.info("sample=%d human=%s moving=%s static=%s moving_m=%s static_m=%s energy=(%s,%s)", index, data.human_present, data.moving_target, data.stationary_target, data.moving_distance_m, data.stationary_distance_m, data.moving_energy, data.stationary_energy)
            time.sleep(1.0 / max(1, int(config["radar"].get("update_hz", 10))))
    finally:
        radar.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
