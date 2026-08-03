#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import logging
import shutil
import subprocess

from visionguard.config import load_config, setup_logging


LOGGER = logging.getLogger("test_i2c")


def main() -> int:
    config = load_config()
    setup_logging(config)
    imu = config.get("imu", {})
    bus = int(imu.get("i2c_bus", 1))
    if shutil.which("i2cdetect") is None:
        LOGGER.warning("i2cdetect not found. Install with: sudo apt install -y i2c-tools")
        return 0
    result = subprocess.run(["i2cdetect", "-y", str(bus)], check=False, text=True, capture_output=True)
    if result.stdout:
        LOGGER.info("I2C scan bus %s:\n%s", bus, result.stdout.rstrip())
    if result.stderr:
        LOGGER.warning("I2C scan stderr:\n%s", result.stderr.rstrip())
    LOGGER.info("Expected BNO080/BNO085 addresses: 0x%02X or 0x%02X", int(imu.get("address_primary", 0x4B)), int(imu.get("address_fallback", 0x4A)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
