#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import argparse
import logging
import time

from visionguard.camera.usb_camera import USBCamera
from visionguard.config import load_config, setup_logging
from visionguard.fusion.risk_fusion import RiskFusion
from visionguard.hud.hud_display import HUDDisplay
from visionguard.imu.bno080 import BNO080
from visionguard.radar.ld2410b import LD2410B
from visionguard.tof.sdam_tof import SDAMToF
from visionguard.voice.voice_module import VoiceModule
from visionguard.yolo.openvino_yolo import OpenVINOYOLO


LOGGER = logging.getLogger("test_hud")
CAMERA_NAMES = ("front_main", "rear_left", "rear_right")


def main() -> int:
    parser = argparse.ArgumentParser(description="Test OpenCV HUD rendering.")
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--no-window", action="store_true", help="Render only, do not show an OpenCV window")
    args = parser.parse_args()
    config = load_config()
    setup_logging(config)
    cameras = {name: USBCamera(name, config["cameras"][name], mock=True) for name in CAMERA_NAMES}
    imu = BNO080(config["imu"], mock=True)
    tof = SDAMToF(config["tof"], mock=True)
    radar = LD2410B(config["radar"], mock=True)
    voice = VoiceModule(config["voice"], mock=True)
    yolo = OpenVINOYOLO(config["yolo"], mock=True)
    fusion_config = dict(config.get("fusion", {}))
    fusion_config["warning_distance_m"] = config["tof"].get("warning_distance_m", 2.0)
    fusion_config["danger_distance_m"] = config["tof"].get("danger_distance_m", 1.0)
    fusion = RiskFusion(fusion_config)
    hud_config = dict(config["hud"])
    hud_config["enabled"] = not args.no_window
    hud_config["module_modes"] = {name: "mock" for name in CAMERA_NAMES} | {"imu": "mock", "tof": "mock", "radar": "mock", "voice": "mock", "yolo": "mock"}
    hud = HUDDisplay(hud_config, mock=True)
    start = time.time()
    try:
        while time.time() - start < args.duration:
            frames = {name: camera.read() for name, camera in cameras.items()}
            state = fusion.update(tof.read(), radar.read(), yolo.infer(frames["front_main"].frame), imu.read(), voice.read(), fps=20.0)
            if args.no_window:
                frame = hud.render(state, frames["front_main"], frames["rear_left"], frames["rear_right"])
                LOGGER.info("HUD render shape=%s risk=%s", frame.shape, state.risk_level)
            else:
                if not hud.show(state, frames["front_main"], frames["rear_left"], frames["rear_right"]):
                    break
            time.sleep(0.05)
    finally:
        hud.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
