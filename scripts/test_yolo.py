#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import argparse
import logging

from visionguard.camera.usb_camera import USBCamera
from visionguard.config import load_config, setup_logging
from visionguard.yolo.openvino_yolo import OpenVINOYOLO


LOGGER = logging.getLogger("test_yolo")


def main() -> int:
    parser = argparse.ArgumentParser(description="Test YOLO mock/OpenVINO inference.")
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--real", action="store_true")
    args = parser.parse_args()
    config = load_config()
    setup_logging(config)
    yolo_mock = True if args.mock else False if args.real else config["yolo"].get("mode", "mock") == "mock"
    camera = USBCamera("front_main", config["cameras"]["front_main"], mock=True)
    yolo = OpenVINOYOLO(config["yolo"], mock=yolo_mock)
    yolo.load()
    frame = camera.read()
    detections = yolo.infer(frame.frame)
    for det in detections:
        LOGGER.info("det class=%s conf=%.2f box=(%.0f,%.0f,%.0f,%.0f) distance=%s", det.class_name, det.confidence, det.x1, det.y1, det.x2, det.y2, det.distance_m)
    LOGGER.info("detections=%d", len(detections))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
