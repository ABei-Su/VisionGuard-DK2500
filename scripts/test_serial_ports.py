#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import logging

from visionguard.config import load_config, setup_logging


LOGGER = logging.getLogger("test_serial_ports")


def main() -> int:
    config = load_config()
    setup_logging(config)
    try:
        from serial.tools import list_ports
    except ImportError:
        LOGGER.warning("pyserial is not installed. Run: pip install -r requirements.txt")
        return 0
    ports = list(list_ports.comports())
    if not ports:
        LOGGER.warning("No serial ports detected")
    for port in ports:
        LOGGER.info("port=%s desc=%s hwid=%s", port.device, port.description, port.hwid)
    LOGGER.info("Configured TOF port: %s", config.get("tof", {}).get("port"))
    LOGGER.info("Configured radar port: %s", config.get("radar", {}).get("port"))
    LOGGER.info("Configured voice port: %s", config.get("voice", {}).get("port"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
