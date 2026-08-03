#!/usr/bin/env python3
from __future__ import annotations

import glob
import shutil
import subprocess


def main() -> int:
    print("VisionGuard USB topology check")
    tool = shutil.which("lsusb")
    if tool:
        result = subprocess.run([tool, "-t"], text=True, capture_output=True)
        print("\nUSB device tree:")
        print((result.stdout or result.stderr or "WARN lsusb -t produced no output").rstrip())
    else:
        print("WARN lsusb not found. Install usbutils if detailed USB topology is needed.")

    _list("Video devices", sorted(glob.glob("/dev/video*")))
    _list("USB serial devices", sorted(glob.glob("/dev/ttyUSB*")))
    _list("USB ACM devices", sorted(glob.glob("/dev/ttyACM*")))
    print("\nNotes:")
    print("- Three cameras should keep priority on stable USB ports.")
    print("- T-MINI PLUS and voice modules can use a powered USB hub during development.")
    print("- T-MINI PLUS can later migrate to CON3 UART after protocol and IO level are verified.")
    print("- Avoid passive hubs for the three-camera path when possible.")
    return 0


def _list(title: str, devices: list[str]) -> None:
    print(f"\n{title}:")
    if not devices:
        print("WARN none found")
        return
    for dev in devices:
        print(f"PASS {dev}")


if __name__ == "__main__":
    raise SystemExit(main())
