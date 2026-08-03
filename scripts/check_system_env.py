#!/usr/bin/env python3
from __future__ import annotations

import glob
import grp
import importlib.util
import os
import platform
import pwd
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_MODULES = [
    ("cv2", "opencv-python"),
    ("numpy", "numpy"),
    ("yaml", "pyyaml"),
    ("serial", "pyserial"),
]
REQUIRED_GROUPS = ["video", "dialout", "i2c"]


class Reporter:
    def __init__(self) -> None:
        self.failures = 0
        self.warnings = 0

    def pass_(self, message: str) -> None:
        print(f"PASS {message}")

    def warn(self, message: str) -> None:
        self.warnings += 1
        print(f"WARN {message}")

    def fail(self, message: str) -> None:
        self.failures += 1
        print(f"FAIL {message}")


def main() -> int:
    reporter = Reporter()
    print("VisionGuard system environment check")
    print(f"Project root: {ROOT}")

    _check_python(reporter)
    _check_venv(reporter)
    _check_modules(reporter)
    _check_devices(reporter)
    _check_groups(reporter)
    _check_config(reporter)
    _print_next_steps(reporter)
    return 1 if reporter.failures else 0


def _check_python(reporter: Reporter) -> None:
    version = sys.version_info
    text = platform.python_version()
    if version.major == 3 and version.minor >= 10:
        reporter.pass_(f"Python version {text}")
    else:
        reporter.fail(f"Python version {text}; Python 3.10+ recommended")


def _check_venv(reporter: Reporter) -> None:
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    if in_venv:
        reporter.pass_(f"Running inside venv: {sys.prefix}")
    else:
        reporter.warn("Not running inside a virtual environment. Recommended: source .venv/bin/activate")


def _check_modules(reporter: Reporter) -> None:
    for module_name, package_name in REQUIRED_MODULES:
        if importlib.util.find_spec(module_name) is None:
            reporter.fail(f"Missing Python module {module_name}. Install with: pip install {package_name}")
        else:
            reporter.pass_(f"Python module available: {module_name}")


def _check_devices(reporter: Reporter) -> None:
    _check_glob(reporter, "/dev/video*", "Video devices", warn_only=True)
    _check_glob(reporter, "/dev/i2c-*", "I2C devices", warn_only=True)
    _check_glob(reporter, "/dev/ttyUSB*", "USB serial devices", warn_only=True)


def _check_glob(reporter: Reporter, pattern: str, label: str, warn_only: bool = True) -> None:
    matches = sorted(glob.glob(pattern))
    if matches:
        reporter.pass_(f"{label}: {', '.join(matches)}")
    elif warn_only:
        reporter.warn(f"{label}: none found for {pattern}")
    else:
        reporter.fail(f"{label}: none found for {pattern}")


def _check_groups(reporter: Reporter) -> None:
    user = pwd.getpwuid(os.getuid()).pw_name
    groups = _current_group_names(user)
    reporter.pass_(f"Current user: {user}")
    for group in REQUIRED_GROUPS:
        if group in groups:
            reporter.pass_(f"User is in group: {group}")
        else:
            reporter.warn(f"User is not in group: {group}. Run: bash scripts/setup_permissions.sh then re-login")


def _current_group_names(user: str) -> set[str]:
    gids = os.getgroups()
    names = {grp.getgrgid(gid).gr_name for gid in gids}
    for entry in grp.getgrall():
        if user in entry.gr_mem:
            names.add(entry.gr_name)
    return names


def _check_config(reporter: Reporter) -> None:
    config = ROOT / "configs" / "hardware.yaml"
    real_example = ROOT / "configs" / "hardware_real_example.yaml"
    if config.exists():
        reporter.pass_(f"Config exists: {config}")
    else:
        reporter.fail(f"Missing config: {config}")
    if real_example.exists():
        reporter.pass_(f"Real hardware template exists: {real_example}")
    else:
        reporter.warn(f"Missing real hardware template: {real_example}")


def _print_next_steps(reporter: Reporter) -> None:
    print("")
    print("Next steps:")
    if reporter.failures:
        print("1. Fix FAIL items first, usually missing Python dependencies or missing config files.")
        print("2. Run: pip install -r requirements.txt")
    else:
        print("1. Connect the front USB camera and run: python scripts/list_cameras.py")
        print("2. Test front camera: python scripts/test_camera.py --camera front_main --real --preview")
        print("3. Keep other modules in mock mode until each hardware device is verified.")
    if reporter.warnings:
        print("4. Review WARN items before real hardware bring-up, especially groups and device nodes.")
    print("5. See docs/hardware_bringup_checklist.md for the full sequence.")


if __name__ == "__main__":
    raise SystemExit(main())
