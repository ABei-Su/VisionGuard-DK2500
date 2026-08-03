#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import argparse
import logging
import os
import time

from visionguard.camera.usb_camera import USBCamera
from visionguard.config import load_config, setup_logging


LOGGER = logging.getLogger("test_camera")
NO_DISPLAY_MESSAGE = "No DISPLAY detected. Use Remote Desktop terminal for --preview, or run without --preview."
CAMERA_CHOICES = ("front_main", "rear_left", "rear_right")


def main() -> int:
    parser = argparse.ArgumentParser(description="Test USB camera in mock or real mode.")
    parser.add_argument("--camera", choices=CAMERA_CHOICES, default="front_main")
    parser.add_argument("--device", help="Override configured camera device, e.g. /dev/video2")
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--frames", type=int, default=60)
    args = parser.parse_args()

    config = load_config()
    setup_logging(config)

    if args.preview and not _display_available():
        LOGGER.error(NO_DISPLAY_MESSAGE)
        return 2

    cam_config = dict(config["cameras"][args.camera])
    if args.device:
        cam_config["device"] = args.device
        cam_config["logical_name"] = args.device
        LOGGER.info("Using command-line camera device override: %s", args.device)

    mock = True if args.mock else False if args.real else cam_config.get("mode", "mock") == "mock"
    camera_name = args.camera if not args.device else Path(args.device).name
    camera = USBCamera(camera_name, cam_config, mock=mock)
    camera.open()

    try:
        for index in range(args.frames):
            frame = camera.read()
            LOGGER.info("frame=%d source=%s shape=%s fps=%.1f", index, frame.source, frame.frame.shape, frame.fps)
            if args.preview:
                import cv2

                cv2.imshow(f"VisionGuard {frame.source}", frame.frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    break
            time.sleep(1.0 / max(1.0, frame.fps))
    finally:
        camera.release()
        if args.preview:
            try:
                import cv2

                cv2.destroyAllWindows()
            except Exception as exc:
                LOGGER.debug("Ignoring OpenCV window cleanup error: %s", exc)
    return 0


def _display_available() -> bool:
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        return False
    return True


if __name__ == "__main__":
    raise SystemExit(main())
