#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.config import load_config


class Reporter:
    def __init__(self) -> None:
        self.pass_count = 0
        self.warn_count = 0
        self.fail_count = 0

    def pass_(self, msg: str) -> None:
        self.pass_count += 1
        print(f"PASS {msg}")

    def warn(self, msg: str) -> None:
        self.warn_count += 1
        print(f"WARN {msg}")

    def fail(self, msg: str) -> None:
        self.fail_count += 1
        print(f"FAIL {msg}")


def main() -> int:
    reporter = Reporter()
    print("VisionGuard project status report")
    print(f"Project root: {ROOT}")
    try:
        config = load_config(ROOT / "configs" / "hardware.yaml")
        reporter.pass_("configs/hardware.yaml loaded")
    except Exception as exc:
        reporter.fail(f"Unable to load configs/hardware.yaml: {exc}")
        _summary(reporter)
        return 1

    _report_modules(config, reporter)
    _check_camera_nodes(config, reporter)
    _check_openvino(reporter)
    _check_models(reporter)
    _check_artifacts(reporter)
    _check_snapshots(reporter)
    _check_deliverables(reporter)
    _check_docs(reporter)
    _project_stage_summary(config)
    _summary(reporter)
    return 1 if reporter.fail_count else 0


def _report_modules(config: dict[str, Any], reporter: Reporter) -> None:
    print("\nModule configuration:")
    for name, cam in config.get("cameras", {}).items():
        print(f"  camera.{name}: mode={cam.get('mode')} device={cam.get('device')}")
    yolo = config.get("yolo", {})
    print(f"  yolo: mode={yolo.get('mode')} model={yolo.get('model') or yolo.get('model_path')} device={yolo.get('device')} allowed_classes={','.join(str(v) for v in yolo.get('allowed_classes', []))}")
    for key in ("imu", "voice"):
        section = config.get(key, {})
        extra = f" mock_random_commands={section.get('mock_random_commands')}" if key == "voice" else ""
        print(f"  {key}: mode={section.get('mode')} interface={section.get('interface', '')}{extra}")
    lidar = config.get("lidar", {})
    print(f"  lidar: enabled={lidar.get('enabled')} mode={lidar.get('mode')} type={lidar.get('type')} port={lidar.get('port')} baud={lidar.get('baud')} scan_hz={lidar.get('scan_hz')} angle_offset={lidar.get('angle_offset_deg')}")
    print(f"  lidar sectors: front={lidar.get('front_sector_deg')} front_left={lidar.get('front_left_sector_deg')} left={lidar.get('left_sector_deg')} rear_left={lidar.get('rear_left_sector_deg')} rear={lidar.get('rear_sector_deg')} rear_right={lidar.get('rear_right_sector_deg')} right={lidar.get('right_sector_deg')} front_right={lidar.get('front_right_sector_deg')}")
    alert = config.get("alert", {})
    print(f"  alert: enabled={alert.get('enabled')} mode={alert.get('mode')} pwm_enabled={alert.get('pwm_enabled')} buzzer_cooldown_s={alert.get('buzzer_cooldown_s')}")
    print(f"  alert pins: left={alert.get('left_motor_pin')} right={alert.get('right_motor_pin')} buzzer={alert.get('buzzer_pin')} led={alert.get('led_pin')}")
    print(f"  legacy tof: mode={config.get('tof', {}).get('mode')} optional={config.get('tof', {}).get('optional', False)}")
    print(f"  legacy radar: mode={config.get('radar', {}).get('mode')} optional={config.get('radar', {}).get('optional', False)}")
    legacy_fusion = config.get("legacy_fusion", {})
    print(f"  legacy_fusion: enabled={legacy_fusion.get('enabled')} allow_mock_risk={legacy_fusion.get('allow_mock_risk')}")
    print("  spatial fusion: available (LiDAR primary + YOLO + IMU + Voice; legacy TOF/RADAR only when legacy_fusion.enabled=true)")

    expected = {
        "front_main": ("real", "/dev/video4"),
        "rear_left": ("real", "/dev/video0"),
        "rear_right": ("real", "/dev/video2"),
    }
    cameras = config.get("cameras", {})
    for name, (mode, device) in expected.items():
        cam = cameras.get(name, {})
        if str(cam.get("mode", "")).lower() == mode and str(cam.get("device", "")) == device:
            reporter.pass_(f"{name} mapping is {mode} {device}")
        else:
            reporter.fail(f"{name} mapping mismatch: mode={cam.get('mode')} device={cam.get('device')}")
    if str(yolo.get("mode", "")).lower() == "real":
        reporter.pass_("YOLO mode is real")
    else:
        reporter.warn(f"YOLO mode is {yolo.get('mode')}; real is expected for current stage")
    if yolo.get("allowed_classes"):
        reporter.pass_("YOLO allowed_classes configured")
    else:
        reporter.fail("YOLO allowed_classes missing")
    for key in ("imu", "voice"):
        if str(config.get(key, {}).get("mode", "")).lower() == "mock":
            reporter.pass_(f"{key.upper()} remains mock")
        else:
            reporter.warn(f"{key.upper()} mode is {config.get(key, {}).get('mode')}; hardware may not be ready")
    for key in ("tof", "radar"):
        if str(config.get(key, {}).get("mode", "")).lower() == "mock":
            reporter.pass_(f"legacy {key.upper()} remains mock")
        else:
            reporter.warn(f"legacy {key.upper()} mode is {config.get(key, {}).get('mode')}")
    if str(lidar.get("mode", "")).lower() == "mock":
        reporter.pass_("LiDAR defaults to mock while waiting for T-MINI PLUS")
    else:
        reporter.warn("LiDAR is not mock; verify T-MINI PLUS hardware")
    if str(alert.get("mode", "")).lower() == "mock":
        reporter.pass_("Alert defaults to mock while waiting for motor/buzzer/LED driver hardware")
    else:
        reporter.warn("Alert is not mock; verify GPIO/PWM driver wiring")
    legacy_fusion = config.get("legacy_fusion", {})
    if legacy_fusion.get("enabled") is False and legacy_fusion.get("allow_mock_risk") is False:
        reporter.pass_("legacy_fusion disabled by default; mock TOF/RADAR cannot drive main spatial risk")
    else:
        reporter.warn(f"legacy_fusion is enabled or allows mock risk: {legacy_fusion}")
    if config.get("voice", {}).get("mock_random_commands") is False:
        reporter.pass_("voice.mock_random_commands disabled by default")
    else:
        reporter.warn("voice.mock_random_commands is enabled; demo may emit autonomous mock commands")


def _check_camera_nodes(config: dict[str, Any], reporter: Reporter) -> None:
    print("\nCamera device nodes:")
    for name in ("front_main", "rear_left", "rear_right"):
        device = Path(str(config.get("cameras", {}).get(name, {}).get("device", "")))
        if device.exists():
            reporter.pass_(f"{name} device exists: {device}")
        else:
            reporter.warn(f"{name} device node not visible in this shell: {device}")


def _check_openvino(reporter: Reporter) -> None:
    print("\nOpenVINO:")
    if importlib.util.find_spec("openvino") is None:
        reporter.fail("OpenVINO is not importable")
        return
    try:
        import openvino as ov
        reporter.pass_(f"OpenVINO import OK: version={getattr(ov, '__version__', 'unknown')}")
        try:
            from openvino import Core
        except Exception:
            from openvino.runtime import Core
        core = Core()
        devices = list(getattr(core, "available_devices", []))
        if devices:
            reporter.pass_("OpenVINO devices: " + ", ".join(devices))
        else:
            reporter.warn("OpenVINO import OK but no devices listed")
    except Exception as exc:
        reporter.fail(f"OpenVINO check failed: {exc}")


def _check_models(reporter: Reporter) -> None:
    print("\nYOLO model files:")
    for rel in ("models/yolov8n_openvino_model/yolov8n.xml", "models/yolov8n_openvino_model/yolov8n.bin", "models/yolov8n.onnx"):
        path = ROOT / rel
        if path.exists():
            reporter.pass_(f"model exists: {rel}")
        else:
            reporter.fail(f"model missing: {rel}")


def _check_artifacts(reporter: Reporter) -> None:
    print("\nDemo artifacts:")
    for rel in ("data/openvino_yolo_filtered.jpg", "data/tmini_plus_lidar_plot.png"):
        path = ROOT / rel
        if path.exists():
            reporter.pass_(f"artifact exists: {rel}")
        else:
            reporter.warn(f"optional artifact not found: {rel}")


def _check_snapshots(reporter: Reporter) -> None:
    print("\nSnapshots:")
    expected = ROOT / "snapshots" / "visionguard_threecam_yolo_real_filtered_20260525_001413.tar.gz"
    if expected.exists():
        reporter.pass_(f"current final snapshot exists: {expected.relative_to(ROOT)}")
    else:
        reporter.warn("expected final snapshot missing: snapshots/visionguard_threecam_yolo_real_filtered_20260525_001413.tar.gz")


def _check_deliverables(reporter: Reporter) -> None:
    print("\nDeliverables:")
    for rel in (
        "deliverables/visionguard_threecam_yolo_real_package.tar.gz",
        "deliverables/visionguard_final_stage_package.tar.gz",
        "deliverables/visionguard_pre_hardware_software_ready_package.tar.gz",
        "deliverables/visionguard_pre_hardware_algorithm_optimized_package.tar.gz",
    ):
        path = ROOT / rel
        if path.exists():
            reporter.pass_(f"deliverable exists: {rel}")
        else:
            reporter.warn(f"deliverable missing: {rel}")


def _check_docs(reporter: Reporter) -> None:
    print("\nKey documents:")
    docs = [
        "AGENTS.md",
        "docs/new_codex_start_prompt.md",
        "docs/PROJECT_HANDOFF_SUMMARY.md",
        "docs/project_current_status.md",
        "docs/next_tasks.md",
        "docs/openvino_yolo_bringup.md",
        "docs/dk2500_con3_pin_plan.md",
        "docs/visionguard_hardware_wiring_overview.md",
        "docs/visionguard_full_hardware_connection_guide.md",
        "docs/FUTURE_SESSION_CHECKLIST.md",
        "docs/tmini_plus_lidar_bringup.md",
        "docs/updated_hardware_architecture.md",
        "docs/spatial_fusion_design.md",
    ]
    for rel in docs:
        path = ROOT / rel
        if path.exists():
            reporter.pass_(f"doc exists: {rel}")
        else:
            reporter.warn(f"doc missing: {rel}")


def _project_stage_summary(config: dict[str, Any]) -> None:
    print("\nCurrent hardware architecture summary:")
    print("  Stable base: three real USB cameras + OpenVINO YOLO real inference on front_main only.")
    print("  New planning track: T-MINI PLUS is the main 360 degree distance radar, defaulting to mock until hardware arrives.")
    print("  SDAM TOF and HLK-LD2410B are legacy optional modules and remain mock; legacy_fusion is disabled by default.")
    print("  IMU, voice, and alert hardware are still mock/interface-reserved.")
    print("  Next recommended bring-up: BNO080/BNO085 I2C detection, then T-MINI PLUS mock-to-real UART test.")


def _summary(reporter: Reporter) -> None:
    print(f"\nSummary: PASS={reporter.pass_count} WARN={reporter.warn_count} FAIL={reporter.fail_count}")


if __name__ == "__main__":
    raise SystemExit(main())
