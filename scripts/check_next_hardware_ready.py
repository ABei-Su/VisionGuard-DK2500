#!/usr/bin/env python3
from __future__ import annotations

import glob
import importlib.util
import os
import sys
from pathlib import Path

try:
    import grp
except ModuleNotFoundError as exc:
    if exc.name != "grp":
        raise
    grp = None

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
    if grp is None:
        print("This hardware check requires the grp module. Run it on the Linux target.", file=sys.stderr)
        return 1
    reporter = Reporter()
    print("VisionGuard next hardware readiness check")
    try:
        config = load_config(ROOT / "configs" / "hardware.yaml")
        reporter.pass_("configs/hardware.yaml loaded")
    except Exception as exc:
        reporter.fail(f"config load failed: {exc}")
        _summary(reporter)
        return 1
    _check_cameras(config, reporter)
    _check_openvino(reporter)
    _check_models(reporter)
    _report_new_hardware_plan(config, reporter)
    _check_i2c(reporter)
    _check_uart(reporter)
    _check_groups(reporter)
    print("\nNext recommended steps:")
    print("1. Fix/confirm BNO080/BNO085 I2C detection on CON3 I2C0.")
    print("2. Receive T-MINI PLUS and run scripts/test_tmini_plus_lidar.py --mode real --port /dev/ttyUSB0 --baud 230400.")
    print("3. Add a powered USB hub if T-MINI PLUS / voice USB devices share ports with cameras.")
    print("4. Add MOSFET-driven alert motor/buzzer/LED modules and test scripts/test_alert.py first in dry-run.")
    _summary(reporter)
    return 1 if reporter.fail_count else 0


def _check_cameras(config: dict, reporter: Reporter) -> None:
    print("\nCameras:")
    for name in ("front_main", "rear_left", "rear_right"):
        cam = config.get("cameras", {}).get(name, {})
        dev = Path(str(cam.get("device", "")))
        mode = str(cam.get("mode", "unknown"))
        if mode == "real" and dev.exists():
            reporter.pass_(f"camera {name} REAL node exists: {dev}")
        elif mode == "real":
            reporter.warn(f"camera {name} REAL node not visible in this shell: {dev}")
        else:
            reporter.warn(f"camera {name} mode={mode}; expected real for current stage")


def _check_openvino(reporter: Reporter) -> None:
    print("\nYOLO/OpenVINO:")
    if importlib.util.find_spec("openvino") is None:
        reporter.fail("OpenVINO not importable")
    else:
        reporter.pass_("OpenVINO importable")


def _check_models(reporter: Reporter) -> None:
    for rel in ("models/yolov8n_openvino_model/yolov8n.xml", "models/yolov8n_openvino_model/yolov8n.bin", "models/yolov8n.onnx"):
        if (ROOT / rel).exists():
            reporter.pass_(f"model present: {rel}")
        else:
            reporter.fail(f"model missing: {rel}")


def _report_new_hardware_plan(config: dict, reporter: Reporter) -> None:
    print("\nNew hardware architecture:")
    lidar = config.get("lidar", {})
    alert = config.get("alert", {})
    print(f"  LiDAR: mode={lidar.get('mode')} type={lidar.get('type')} port={lidar.get('port')} baud={lidar.get('baud')} (waiting for T-MINI PLUS)")
    print(f"  IMU: mode={config.get('imu', {}).get('mode')} (waiting for BNO080/BNO085 scan)")
    print(f"  Voice: mode={config.get('voice', {}).get('mode')} (interface TBD)")
    print(f"  Alert: mode={alert.get('mode')} (GPIO/PWM + MOSFET modules TBD)")
    print(f"  Legacy TOF: mode={config.get('tof', {}).get('mode')} optional={config.get('tof', {}).get('optional', False)}")
    print(f"  Legacy RADAR: mode={config.get('radar', {}).get('mode')} optional={config.get('radar', {}).get('optional', False)}")
    if str(lidar.get("mode", "mock")) == "mock":
        reporter.pass_("LiDAR remains mock until T-MINI PLUS arrives")
    else:
        reporter.warn("LiDAR is not mock; verify hardware is connected before demos")
    if str(alert.get("mode", "mock")) == "mock":
        reporter.pass_("Alert remains mock/dry-run until driver hardware is installed")
    else:
        reporter.warn("Alert is not mock; verify MOSFET/driver hardware before enabling pins")


def _check_i2c(reporter: Reporter) -> None:
    nodes = sorted(glob.glob("/dev/i2c-*"))
    if nodes:
        reporter.pass_("I2C nodes: " + ", ".join(nodes))
    else:
        reporter.warn("No /dev/i2c-* nodes found yet; OK before BNO080/BNO085 bring-up")


def _check_uart(reporter: Reporter) -> None:
    nodes = sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*"))
    if nodes:
        reporter.pass_("USB serial nodes: " + ", ".join(nodes))
    else:
        reporter.warn("No USB serial nodes found; OK before T-MINI PLUS/voice hardware arrives")


def _check_groups(reporter: Reporter) -> None:
    try:
        group_names = {grp.getgrgid(gid).gr_name for gid in os.getgroups()}
    except Exception:
        group_names = set()
    for name in ("video", "dialout", "i2c"):
        if name in group_names:
            reporter.pass_(f"current user is in {name} group")
        else:
            reporter.warn(f"current user is not in {name} group; run scripts/setup_permissions.sh if needed")


def _summary(reporter: Reporter) -> None:
    print(f"\nSummary: PASS={reporter.pass_count} WARN={reporter.warn_count} FAIL={reporter.fail_count}")


if __name__ == "__main__":
    raise SystemExit(main())
