#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import logging
import traceback

from visionguard.alert.alert_policy import build_alert_command
from visionguard.alert.mock_alert import MockAlertOutput
from visionguard.camera.usb_camera import USBCamera
from visionguard.config import load_config, setup_logging
from visionguard.fusion.risk_fusion import RiskFusion
from visionguard.fusion.spatial_awareness import compute_spatial_awareness
from visionguard.hud.hud_display import HUDDisplay
from visionguard.imu.bno080 import BNO080
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.radar.ld2410b import LD2410B
from visionguard.tof.sdam_tof import SDAMToF
from visionguard.voice.voice_module import VoiceModule
from visionguard.yolo.openvino_yolo import OpenVINOYOLO


LOGGER = logging.getLogger("run_all_mock")
CAMERA_NAMES = ("front_main", "rear_left", "rear_right")


def main() -> int:
    config = load_config()
    setup_logging(config)
    checks: list[tuple[str, bool, str]] = []
    try:
        cameras = {name: USBCamera(name, config["cameras"][name], mock=True) for name in CAMERA_NAMES}
        imu = BNO080(config["imu"], mock=True)
        tof = SDAMToF(config["tof"], mock=True)
        radar = LD2410B(config["radar"], mock=True)
        voice = VoiceModule(config["voice"], mock=True)
        yolo = OpenVINOYOLO(config["yolo"], mock=True)
        lidar = TMiniPlusLidar(mode="mock", scenario="front_obstacle", scan_hz=float(config.get("lidar", {}).get("scan_hz", 10)))
        alert = MockAlertOutput(config.get("alert", {}))
        fusion_config = dict(config.get("fusion", {}))
        fusion_config["warning_distance_m"] = config["tof"].get("warning_distance_m", 2.0)
        fusion_config["danger_distance_m"] = config["tof"].get("danger_distance_m", 1.0)
        fusion = RiskFusion(fusion_config)
        hud_config = dict(config["hud"])
        hud_config["module_modes"] = {name: "mock" for name in CAMERA_NAMES} | {"imu": "mock", "tof": "mock", "radar": "mock", "voice": "mock", "yolo": "mock", "lidar": "mock", "alert": "mock"}
        hud = HUDDisplay(hud_config, mock=True)

        frames = {name: camera.read() for name, camera in cameras.items()}
        imu_data = imu.read()
        tof_data = tof.read()
        radar_data = radar.read()
        voice_command = voice.read()
        detections = yolo.infer(frames["front_main"].frame)
        lidar.open()
        alert.open()
        lidar_scan = lidar.read_scan()
        lidar_summary = lidar.summarize_scan(lidar_scan)
        spatial_state = compute_spatial_awareness(detections, lidar_summary, imu_data, tof_data, radar_data, voice_command, _spatial_config(config, config.get("lidar", {})))
        alert_command = build_alert_command(spatial_state, config.get("alert", {}), voice_command.command)
        alert.apply(alert_command)
        state = fusion.update(tof_data, radar_data, detections, imu_data, voice_command, fps=20.0)
        state.extra.update({"lidar_scan": lidar_scan, "lidar_summary": lidar_summary, "spatial_awareness": spatial_state, "alert_command": alert_command})
        hud_frame = hud.render(state, frames["front_main"], frames["rear_left"], frames["rear_right"])

        for name, frame in frames.items():
            checks.append((f"{name} camera mock", frame.frame.size > 0, str(frame.frame.shape)))
        checks.extend([
            ("imu mock", abs(imu_data.yaw) >= 0.0, f"yaw={imu_data.yaw:.2f}"),
            ("tof mock", tof_data.valid and tof_data.distance_m is not None, f"distance={tof_data.distance_m:.2f}m"),
            ("radar mock", radar_data.human_present in (True, False), f"present={radar_data.human_present}"),
            ("voice mock", voice_command.command in config["voice"]["commands"] + [None], f"command={voice_command.command}"),
            ("yolo mock", len(detections) >= 1, f"detections={len(detections)}"),
            ("fusion", state.risk_level in {"SAFE", "NOTICE", "WARNING", "DANGER"}, f"risk={state.risk_level}"),
            ("lidar mock", lidar_summary.valid_points > 0, f"nearest={lidar_summary.nearest_distance_m:.2f}m" if lidar_summary.nearest_distance_m else "nearest=n/a"),
            ("spatial awareness", spatial_state.risk_level in {"SAFE", "NOTICE", "WARNING", "DANGER"}, f"risk={spatial_state.risk_level}"),
            ("alert mock", alert_command.pattern in {"off", "notice", "short", "pulse", "continuous", "left_pulse", "right_pulse", "both_pulse", "front", "rear", "danger", "warning"}, f"pattern={alert_command.pattern}"),
            ("hud render", hud_frame.size > 0, str(hud_frame.shape)),
        ])
    except Exception as exc:
        LOGGER.error("Mock self-test crashed: %s\n%s", exc, traceback.format_exc())
        checks.append(("unexpected exception", False, str(exc)))

    failed = False
    for name, ok, detail in checks:
        LOGGER.info("%s %s - %s", "PASS" if ok else "FAIL", name, detail)
        failed = failed or not ok
    LOGGER.info("%s VisionGuard mock self-test", "FAIL" if failed else "PASS")
    return 1 if failed else 0


def _spatial_config(config: dict, lidar_cfg: dict) -> dict:
    spatial_cfg = dict(lidar_cfg)
    spatial_cfg["legacy_fusion"] = dict(config.get("legacy_fusion", {}))
    spatial_cfg["tof"] = dict(config.get("tof", {}))
    spatial_cfg["radar"] = dict(config.get("radar", {}))
    return spatial_cfg


if __name__ == "__main__":
    raise SystemExit(main())
