#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import argparse
import logging
import random
import time
from datetime import datetime

from visionguard.camera.usb_camera import USBCamera
from visionguard.config import load_config, setup_logging
from visionguard.fusion.risk_fusion import RiskFusion
from visionguard.hud.hud_display import HUDDisplay
from visionguard.imu.bno080 import BNO080
from visionguard.radar.ld2410b import LD2410B
from visionguard.simulation.scripted_scenario import ScriptedScenario
from visionguard.tof.sdam_tof import SDAMToF
from visionguard.voice.voice_module import VoiceModule
from visionguard.yolo.openvino_yolo import OpenVINOYOLO


LOGGER = logging.getLogger("record_mock_demo")


def default_output_path() -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return ROOT / "data" / f"mock_demo_{stamp}.mp4"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Record a no-window VisionGuard mock HUD demo to MP4.")
    parser.add_argument("--config", default="configs/hardware.yaml")
    parser.add_argument("--duration", type=float, default=30.0)
    parser.add_argument("--output", default="")
    parser.add_argument("--fps", type=float, default=20.0)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--scenario", choices=("scripted", "random"), default="scripted")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config(args.config)
    config.setdefault("global", {})["mode"] = "mock"
    config.setdefault("hud", {})["enabled"] = False
    config["hud"]["width"] = args.width
    config["hud"]["height"] = args.height
    for camera_name in ("front_main", "rear_left", "rear_right"):
        config["cameras"][camera_name]["mode"] = "mock"
        config["cameras"][camera_name]["width"] = args.width
        config["cameras"][camera_name]["height"] = args.height
        config["cameras"][camera_name]["fps"] = args.fps
    for key in ("imu", "tof", "radar", "voice", "yolo"):
        config[key]["mode"] = "mock"
    setup_logging(config)

    output = Path(args.output) if args.output else default_output_path()
    if not output.is_absolute():
        output = ROOT / output
    output.parent.mkdir(parents=True, exist_ok=True)

    cv2 = _import_cv2()
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output), fourcc, args.fps, (args.width, args.height))
    if not writer.isOpened():
        LOGGER.error("Failed to open video writer: %s", output)
        return 1

    front = USBCamera("front_main", config["cameras"]["front_main"], mock=True)
    rear_left = USBCamera("rear_left", config["cameras"]["rear_left"], mock=True)
    rear_right = USBCamera("rear_right", config["cameras"]["rear_right"], mock=True)
    config["hud"]["module_modes"] = {"front_main": "mock", "rear_left": "mock", "rear_right": "mock", "imu": "mock", "tof": "mock", "radar": "mock", "voice": "mock", "yolo": "mock"}
    hud = HUDDisplay(config["hud"], mock=True)
    fusion_config = dict(config.get("fusion", {}))
    fusion_config["warning_distance_m"] = config["tof"].get("warning_distance_m", 2.0)
    fusion_config["danger_distance_m"] = config["tof"].get("danger_distance_m", 1.0)
    fusion = RiskFusion(fusion_config)

    random_modules = None
    scenario = ScriptedScenario(start_time=time.time())
    if args.scenario == "random":
        random_modules = _RandomModules(config)
        random_modules.open()

    total_frames = max(1, int(round(args.duration * args.fps)))
    LOGGER.info("Recording %s scenario: duration=%.1fs fps=%.1f frames=%d output=%s", args.scenario, args.duration, args.fps, total_frames, output)
    try:
        for index in range(total_frames):
            elapsed = index / max(1e-6, args.fps)
            front_frame = front.read()
            rear_left_frame = rear_left.read()
            rear_right_frame = rear_right.read()
            if args.scenario == "scripted":
                sample = scenario.sample(elapsed, frame_width=front_frame.width, frame_height=front_frame.height)
                state = fusion.update(sample.tof, sample.radar, sample.detections, sample.imu, sample.voice, fps=args.fps)
                state.extra["scenario_phase"] = sample.phase
                state.extra["scenario_note"] = sample.note
            else:
                assert random_modules is not None
                state = random_modules.next_state(front_frame, fusion, args.fps)
            frame = hud.render(state, front_frame, rear_left_frame, rear_right_frame)
            if frame.shape[1] != args.width or frame.shape[0] != args.height:
                frame = cv2.resize(frame, (args.width, args.height))
            writer.write(frame)
            if index % max(1, int(args.fps * 2)) == 0:
                LOGGER.info("frame=%d/%d risk=%s", index + 1, total_frames, state.risk_level)
    finally:
        writer.release()
        front.release()
        rear_left.release()
        rear_right.release()
        hud.close()
        if random_modules is not None:
            random_modules.close()

    if not output.exists() or output.stat().st_size <= 0:
        LOGGER.error("Video file was not created or is empty: %s", output)
        return 1
    LOGGER.info("MP4 demo saved: %s (%d bytes)", output, output.stat().st_size)
    return 0


class _RandomModules:
    def __init__(self, config: dict) -> None:
        self.imu = BNO080(config["imu"], mock=True)
        self.tof = SDAMToF(config["tof"], mock=True)
        self.radar = LD2410B(config["radar"], mock=True)
        self.voice = VoiceModule(config["voice"], mock=True)
        self.yolo = OpenVINOYOLO(config["yolo"], mock=True)

    def open(self) -> None:
        for module in (self.imu, self.tof, self.radar, self.voice):
            module.open()
        self.yolo.load()

    def next_state(self, front_frame, fusion: RiskFusion, fps: float):
        detections = self.yolo.infer(front_frame.frame)
        if random.random() < 0.12:
            detections = []
        return fusion.update(self.tof.read(), self.radar.read(), detections, self.imu.read(), self.voice.read(), fps=fps)

    def close(self) -> None:
        for module in (self.imu, self.tof, self.radar, self.voice):
            module.close()


def _import_cv2():
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("opencv-python is required to record MP4 demo videos") from exc
    return cv2


if __name__ == "__main__":
    raise SystemExit(main())
