#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import argparse
import logging

from visionguard.camera.usb_camera import list_available_cameras
from visionguard.config import load_config, setup_logging


LOGGER = logging.getLogger("list_cameras")


def main() -> int:
    parser = argparse.ArgumentParser(description="List OpenCV camera indexes and VisionGuard camera config.")
    parser.add_argument("--max-index", type=int, default=8)
    args = parser.parse_args()
    config = load_config()
    setup_logging(config)
    indexes = list_available_cameras(args.max_index)
    LOGGER.info("Available camera indexes: %s", indexes)
    for name, cam in config.get("cameras", {}).items():
        LOGGER.info(
            "%s mode=%s device=%s width=%s height=%s fps=%s logical=%s",
            name,
            str(cam.get("mode", "unknown")).upper(),
            cam.get("device"),
            cam.get("width"),
            cam.get("height"),
            cam.get("fps"),
            cam.get("logical_name"),
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
