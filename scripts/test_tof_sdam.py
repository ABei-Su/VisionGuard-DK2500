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
from visionguard.tof.sdam_tof import SDAMToF, crc16_modbus


LOGGER = logging.getLogger("test_tof_sdam")


def main() -> int:
    parser = argparse.ArgumentParser(description="Test SDAM ToF in mock or real mode.")
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--samples", type=int, default=30)
    args = parser.parse_args()
    config = load_config()
    setup_logging(config)
    mock = True if args.mock else False if args.real else config["tof"].get("mode", "mock") == "mock"
    tof = SDAMToF(config["tof"], mock=mock)
    LOGGER.info("CRC16 Modbus self-check: 0x%04X", crc16_modbus(b"123456789"))
    tof.open()
    tof.start_stream()
    try:
        for index in range(args.samples):
            data = tof.read()
            LOGGER.info("sample=%d valid=%s distance_m=%s distance_mm=%s strength=%s", index, data.valid, None if data.distance_m is None else round(data.distance_m, 3), data.distance_mm, data.signal_strength)
            time.sleep(1.0 / max(1, int(config["tof"].get("update_hz", 20))))
    finally:
        tof.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
