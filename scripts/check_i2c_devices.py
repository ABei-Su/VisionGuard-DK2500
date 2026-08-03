#!/usr/bin/env python3
from __future__ import annotations

import argparse
import glob
import shutil
import subprocess


def main() -> int:
    parser = argparse.ArgumentParser(description="Check I2C readiness for VisionGuard hardware bring-up.")
    parser.add_argument("--scan", action="store_true", help="Run i2cdetect for --bus when available")
    parser.add_argument("--scan-all", action="store_true", help="Run i2cdetect on every /dev/i2c-* bus when available")
    parser.add_argument("--bus", default="0", help="I2C bus number for --scan, default 0")
    parser.add_argument("--target", default="0x4a,0x4b", help="Comma-separated target addresses, default 0x4a,0x4b")
    args = parser.parse_args()

    targets = _parse_targets(args.target)
    print("VisionGuard I2C check")
    print("BNO080/BNO085 recommended wiring: VCC -> CON3 Pin 1 3.3V, GND -> Pin 30, SDA -> Pin 27 I2C0_DAT, SCL -> Pin 28 I2C0_CLK")
    print("Target addresses: " + ", ".join(f"0x{addr:02X}" for addr in targets) + ". Do not power BNO080/BNO085 from 5V.")

    devices = sorted(glob.glob("/dev/i2c-*"))
    if devices:
        for dev in devices:
            print(f"PASS I2C device node found: {dev}")
    else:
        print("WARN No /dev/i2c-* nodes found. Enable I2C or check permissions when hardware arrives.")

    if args.scan_all:
        buses = [dev.rsplit("-", 1)[-1] for dev in devices]
    elif args.scan:
        buses = [str(args.bus)]
    else:
        buses = []
    if buses:
        _scan_buses(buses, targets)
    print("Troubleshooting: check 3.3V, GND, SDA/SCL order, I2C bus number, pull-ups, and whether the module is in I2C mode.")
    print("Next: after wiring BNO080/BNO085, run scripts/test_bno080.py --mode real --bus 0 --address 0x4B.")
    return 0


def _scan_buses(buses: list[str], targets: list[int]) -> None:
    tool = shutil.which("i2cdetect")
    if not tool:
        print("WARN i2cdetect not found. Install with: sudo apt install -y i2c-tools")
        return
    for bus in buses:
        cmd = [tool, "-y", str(bus)]
        print("\nRUN " + " ".join(cmd))
        result = subprocess.run(cmd, text=True, capture_output=True)
        output = result.stdout or ""
        if output:
            print(output.rstrip())
        if result.stderr:
            print(result.stderr.rstrip())
        if result.returncode != 0:
            print("WARN i2cdetect failed. You may need i2c group permission or sudo.")
            continue
        lower = output.lower()
        found = [addr for addr in targets if f"{addr:02x}" in lower]
        if found:
            print("PASS target address found on bus " + str(bus) + ": " + ", ".join(f"0x{addr:02X}" for addr in found))
        else:
            print("WARN target address not found on bus " + str(bus))


def _parse_targets(value: str) -> list[int]:
    targets = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            targets.append(int(part, 0))
        except ValueError:
            print(f"WARN ignoring invalid target address: {part}")
    return targets or [0x4A, 0x4B]


if __name__ == "__main__":
    raise SystemExit(main())
