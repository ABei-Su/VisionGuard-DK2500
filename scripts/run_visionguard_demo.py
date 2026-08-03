#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import argparse
import logging
import time

from visionguard.alert.alert_policy import build_alert_command
from visionguard.alert.gpio_alert import GPIOAlertOutput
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


LOGGER = logging.getLogger("run_visionguard_demo")
CAMERA_NAMES = ("front_main", "rear_left", "rear_right")
RISK_ORDER = {"SAFE": 0, "NOTICE": 1, "WARNING": 2, "DANGER": 3}


def _force_mock(config: dict) -> None:
    config.setdefault("global", {})["mode"] = "mock"
    for name in CAMERA_NAMES:
        config["cameras"][name]["mode"] = "mock"
    for key in ("imu", "tof", "radar", "voice", "yolo", "lidar", "alert"):
        if key in config:
            config[key]["mode"] = "mock"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run VisionGuard mock/real Python demo.")
    parser.add_argument("--config", default="configs/hardware.yaml")
    parser.add_argument("--mock", action="store_true", help="Force all modules to mock mode")
    parser.add_argument("--no-hud", action="store_true", help="Disable OpenCV HUD window")
    parser.add_argument("--duration", type=float, default=0.0, help="Run seconds; 0 means forever")
    parser.add_argument("--log-every", type=float, default=1.0, help="Seconds between summary logs")
    parser.add_argument("--debug", action="store_true", help="Log every frame")
    parser.add_argument("--debug-fusion", action="store_true", help="Print full spatial fusion reasons in summary logs")
    parser.add_argument("--camera-layout-debug", action="store_true", help="Show a camera-focused three-view HUD layout")
    parser.add_argument("--lidar-mock-scenario", default="", help="Override T-MINI PLUS mock scan scenario")
    parser.add_argument("--disable-lidar", action="store_true", help="Disable LiDAR read/spatial LiDAR input")
    parser.add_argument("--disable-alert", action="store_true", help="Disable alert output policy/application")
    args = parser.parse_args()

    config = load_config(args.config)
    if args.mock:
        _force_mock(config)
    if args.no_hud:
        config.setdefault("hud", {})["enabled"] = False
    setup_logging(config, level="DEBUG" if args.debug else None)

    loop_hz = float(config.get("global", {}).get("loop_hz", 20))
    loop_dt = 1.0 / max(1.0, loop_hz)
    fusion_config = dict(config.get("fusion", {}))
    fusion_config["warning_distance_m"] = config.get("tof", {}).get("warning_distance_m", 2.0)
    fusion_config["danger_distance_m"] = config.get("tof", {}).get("danger_distance_m", 1.0)

    cameras = {
        name: USBCamera(name, config["cameras"][name], mock=args.mock or config["cameras"][name].get("mode") == "mock")
        for name in CAMERA_NAMES
    }
    imu = BNO080(config["imu"], mock=args.mock or config["imu"].get("mode") == "mock")
    tof = SDAMToF(config["tof"], mock=args.mock or config["tof"].get("mode") == "mock")
    radar = LD2410B(config["radar"], mock=args.mock or config["radar"].get("mode") == "mock")
    voice = VoiceModule(config["voice"], mock=args.mock or config["voice"].get("mode") == "mock")
    yolo_config = config.get("yolo", {})
    yolo_camera = str(yolo_config.get("camera", "front_main"))
    if yolo_camera != "front_main":
        LOGGER.warning("Only front_main YOLO is enabled in this prototype; ignoring yolo.camera=%s", yolo_camera)
        yolo_camera = "front_main"
    yolo = OpenVINOYOLO(yolo_config, mock=args.mock or yolo_config.get("mode") == "mock" or not config.get("global", {}).get("enable_yolo", True))
    fusion = RiskFusion(fusion_config)

    lidar_cfg = dict(config.get("lidar", {}))
    if args.lidar_mock_scenario:
        lidar_cfg["scenario"] = args.lidar_mock_scenario
    lidar_enabled = bool(lidar_cfg.get("enabled", True)) and not args.disable_lidar
    lidar = _make_lidar(lidar_cfg, force_mock=args.mock) if lidar_enabled else None

    alert_cfg = dict(config.get("alert", {}))
    alert_enabled = bool(alert_cfg.get("enabled", True)) and not args.disable_alert
    alert_output = _make_alert(alert_cfg, force_mock=args.mock) if alert_enabled else None

    module_modes = _module_modes(config)
    if not lidar_enabled:
        module_modes["lidar"] = "disabled"
    if not alert_enabled:
        module_modes["alert"] = "disabled"
    LOGGER.info(
        "Module modes: FRONT_MAIN=%s REAR_LEFT=%s REAR_RIGHT=%s IMU=%s TOF=%s RADAR=%s VOICE=%s YOLO=%s LIDAR=%s ALERT=%s",
        module_modes["front_main"].upper(), module_modes["rear_left"].upper(), module_modes["rear_right"].upper(),
        module_modes["imu"].upper(), module_modes["tof"].upper(), module_modes["radar"].upper(), module_modes["voice"].upper(),
        module_modes["yolo"].upper(), module_modes.get("lidar", "unknown").upper(), module_modes.get("alert", "unknown").upper(),
    )
    hud_config = dict(config["hud"])
    hud_config["module_modes"] = module_modes
    hud_config["camera_layout_debug"] = args.camera_layout_debug
    hud_config["camera_devices"] = {name: str(config.get("cameras", {}).get(name, {}).get("device", "")) for name in CAMERA_NAMES}
    hud = HUDDisplay(hud_config, mock=args.mock)

    modules = [*cameras.values(), imu, tof, radar, voice]
    stats = {"frames": 0, "fps_sum": 0.0, "yolo_ms_sum": 0.0, "yolo_ms_count": 0, "max_risk": "SAFE", "danger_count": 0, "warning_count": 0, "nearest_min": None, "start": None, "end": None}
    last_log_s = 0.0
    interrupted = False
    failed = False
    try:
        for module in modules:
            module.open()
        if lidar is not None:
            try:
                lidar.open()
            except Exception as exc:
                LOGGER.warning("T-MINI PLUS LiDAR real mode unavailable: %s; falling back to mock", exc)
                lidar = _make_lidar({**lidar_cfg, "mode": "mock"}, force_mock=True)
                lidar.open()
                module_modes["lidar"] = "mock"
                hud.module_modes["lidar"] = "MOCK"
        if alert_output is not None:
            alert_output.open()
        yolo.load()
        start = time.time()
        stats["start"] = start
        last = start
        while True:
            frame_start = time.time()
            if args.duration > 0 and frame_start - start >= args.duration:
                break
            frames = {name: camera.read() for name, camera in cameras.items()}
            imu_data = imu.read()
            tof_data = tof.read()
            radar_data = radar.read()
            voice_cmd = voice.read()
            detections = yolo.infer(frames[yolo_camera].frame) if config.get("global", {}).get("enable_yolo", True) else []
            lidar_scan = None
            lidar_summary = None
            if lidar is not None:
                try:
                    lidar_scan = lidar.read_scan()
                    lidar_summary = lidar.summarize_scan(lidar_scan)
                except Exception as exc:
                    LOGGER.warning("LiDAR read failed: %s", exc)
            spatial_state = compute_spatial_awareness(detections, lidar_summary or lidar_scan, imu_data, tof_state=tof_data, radar_state=radar_data, voice_state=voice_cmd, config=_spatial_config(config, lidar_cfg))
            alert_command = build_alert_command(spatial_state, alert_cfg, voice_command=voice_cmd.command) if alert_enabled else None
            if alert_output is not None and alert_command is not None:
                alert_output.apply(alert_command)

            fps = 1.0 / max(1e-6, frame_start - last)
            last = frame_start
            state = fusion.update(tof_data, radar_data, detections, imu_data, voice_cmd, fps=fps)
            state.extra.update({"lidar_scan": lidar_scan, "lidar_summary": lidar_summary, "spatial_awareness": spatial_state, "alert_command": alert_command, "lidar_mode": module_modes.get("lidar", "unknown"), "alert_mode": module_modes.get("alert", "unknown")})
            _update_stats(stats, fps, yolo, spatial_state)
            elapsed = frame_start - start
            should_log = args.debug or elapsed - last_log_s >= max(0.05, args.log_every)
            if should_log:
                reasons = "; ".join(spatial_state.reasons if args.debug_fusion else spatial_state.reasons[:2])
                LOGGER.info(
                    "t=%.1fs risk=%s score=%.0f raw=%s yolo=%s lidar=%s nearest=%s zone=%s imu[%s] alert=%s action=%s reasons=%s",
                    elapsed,
                    spatial_state.stable_risk_level,
                    spatial_state.risk_score,
                    spatial_state.raw_risk_level,
                    _yolo_perf(yolo),
                    module_modes.get("lidar", "unknown"),
                    _fmt(spatial_state.nearest_obstacle_distance_m),
                    spatial_state.nearest_zone,
                    _imu_text(imu_data, module_modes.get("imu", "unknown")),
                    "off" if alert_command is None else alert_command.pattern,
                    spatial_state.recommended_action,
                    reasons,
                )
                last_log_s = elapsed
            if not args.no_hud and config.get("global", {}).get("enable_hud", True) and config.get("hud", {}).get("enabled", True):
                if not hud.show(state, frames["front_main"], frames["rear_left"], frames["rear_right"], delay_ms=1):
                    LOGGER.info("HUD requested exit")
                    break
            sleep_s = loop_dt - (time.time() - frame_start)
            if sleep_s > 0:
                time.sleep(sleep_s)
    except KeyboardInterrupt:
        interrupted = True
        LOGGER.info("KeyboardInterrupt received, stopping VisionGuard demo")
    except Exception as exc:
        failed = True
        LOGGER.error("VisionGuard demo failed: %s", exc)
    finally:
        for module in modules:
            try:
                module.release() if hasattr(module, "release") else module.close()
            except Exception as exc:
                LOGGER.debug("Error while releasing %s: %s", module.__class__.__name__, exc)
        for optional in (lidar, alert_output):
            if optional is not None:
                try:
                    optional.release() if hasattr(optional, "release") else optional.close()
                except Exception as exc:
                    LOGGER.debug("Error while releasing %s: %s", optional.__class__.__name__, exc)
        hud.close()
    _log_summary(stats)
    LOGGER.info("VisionGuard demo stopped")
    if interrupted:
        return 130
    return 1 if failed else 0


def _spatial_config(config: dict, lidar_cfg: dict) -> dict:
    spatial_cfg = dict(lidar_cfg)
    spatial_cfg["legacy_fusion"] = dict(config.get("legacy_fusion", {}))
    spatial_cfg["tof"] = dict(config.get("tof", {}))
    spatial_cfg["radar"] = dict(config.get("radar", {}))
    return spatial_cfg

def _make_lidar(config: dict, force_mock: bool = False) -> TMiniPlusLidar:
    mode = "mock" if force_mock else str(config.get("mode", "mock")).lower()
    return TMiniPlusLidar(
        port=str(config.get("port", "/dev/ttyUSB0")),
        baud=int(config.get("baud", config.get("baudrate", 230400))),
        mode=mode,
        timeout=float(config.get("timeout", config.get("timeout_s", 0.2))),
        scenario=str(config.get("scenario", "clear_room")),
        scan_hz=float(config.get("scan_hz", 10)),
        angle_offset_deg=float(config.get("angle_offset_deg", 0)),
        max_distance_m=float(config.get("max_distance_m", 12.0)),
        min_quality=config.get("min_quality"),
        smoothing_alpha=config.get("smoothing_alpha"),
        history_size=int(config.get("history_size", 5)),
    )


def _make_alert(config: dict, force_mock: bool = False):
    mode = "mock" if force_mock else str(config.get("mode", "mock")).lower()
    if mode == "mock":
        return MockAlertOutput(config)
    return GPIOAlertOutput(config, dry_run=True)


def _module_modes(config: dict) -> dict[str, str]:
    return {"front_main": str(config.get("cameras", {}).get("front_main", {}).get("mode", "unknown")).lower(), "rear_left": str(config.get("cameras", {}).get("rear_left", {}).get("mode", "unknown")).lower(), "rear_right": str(config.get("cameras", {}).get("rear_right", {}).get("mode", "unknown")).lower(), "imu": str(config.get("imu", {}).get("mode", "unknown")).lower(), "tof": str(config.get("tof", {}).get("mode", "unknown")).lower(), "radar": str(config.get("radar", {}).get("mode", "unknown")).lower(), "voice": str(config.get("voice", {}).get("mode", "unknown")).lower(), "yolo": str(config.get("yolo", {}).get("mode", "unknown")).lower(), "lidar": str(config.get("lidar", {}).get("mode", "unknown")).lower(), "alert": str(config.get("alert", {}).get("mode", "unknown")).lower()}


def _update_stats(stats: dict, fps: float, yolo: OpenVINOYOLO, spatial_state) -> None:
    stats["frames"] += 1
    stats["fps_sum"] += fps
    stats["end"] = time.time()
    if yolo.last_inference_ms is not None:
        stats["yolo_ms_sum"] += float(yolo.last_inference_ms)
        stats["yolo_ms_count"] += 1
    if RISK_ORDER.get(spatial_state.stable_risk_level, 0) > RISK_ORDER.get(stats["max_risk"], 0):
        stats["max_risk"] = spatial_state.stable_risk_level
    if spatial_state.stable_risk_level == "DANGER":
        stats["danger_count"] += 1
    if spatial_state.stable_risk_level == "WARNING":
        stats["warning_count"] += 1
    nearest = spatial_state.nearest_obstacle_distance_m
    if nearest is not None:
        stats["nearest_min"] = nearest if stats["nearest_min"] is None else min(float(stats["nearest_min"]), nearest)


def _log_summary(stats: dict) -> None:
    frames = max(1, int(stats["frames"]))
    elapsed = None if stats.get("start") is None or stats.get("end") is None else max(1e-6, float(stats["end"]) - float(stats["start"]))
    avg_fps = (stats["frames"] / elapsed) if elapsed else (stats["fps_sum"] / frames)
    avg_yolo = None if stats["yolo_ms_count"] <= 0 else stats["yolo_ms_sum"] / stats["yolo_ms_count"]
    LOGGER.info(
        "Summary: frames=%d avg_fps=%.1f yolo_avg_ms=%s max_risk=%s danger_count=%d warning_count=%d nearest_min=%s",
        stats["frames"], avg_fps, _fmt(avg_yolo), stats["max_risk"], stats["danger_count"], stats["warning_count"], _fmt(stats["nearest_min"]),
    )


def _imu_text(imu_data, mode: str) -> str:
    if imu_data is None:
        return f"{mode} n/a"
    return f"{mode} yaw={imu_data.yaw:+.1f} pitch={imu_data.pitch:+.1f} roll={imu_data.roll:+.1f}"


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}"


def _yolo_perf(yolo: OpenVINOYOLO) -> str:
    if yolo.mock:
        return "mock"
    if yolo.last_inference_ms is None:
        return "real n/a"
    fps = "n/a" if yolo.last_fps is None else f"{yolo.last_fps:.1f}fps"
    return f"real {yolo.last_inference_ms:.1f}ms {fps}"


if __name__ == "__main__":
    raise SystemExit(main())
