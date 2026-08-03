#!/usr/bin/env python3
from __future__ import annotations

import glob


def main() -> int:
    print("VisionGuard UART/USB-serial check")
    groups = {
        "USB TTL / serial": sorted(glob.glob("/dev/ttyUSB*")),
        "USB ACM": sorted(glob.glob("/dev/ttyACM*")),
        "Possible board UART": sorted(glob.glob("/dev/ttyS*") + glob.glob("/dev/ttyAMA*") + glob.glob("/dev/ttyTHS*")),
    }
    found = False
    for label, devices in groups.items():
        print(f"\n{label}:")
        if devices:
            found = True
            for dev in devices[:20]:
                print(f"PASS {dev}")
        else:
            print("WARN none found")
    if not found:
        print("WARN No UART-like devices found. This is OK before T-MINI PLUS / voice hardware arrives.")
    print("\nT-MINI PLUS planned UART baudrate: 230400.")
    print("T-MINI PLUS UART wiring: module TX -> adapter/board RX, module RX -> adapter/board TX, GND common.")
    print("Legacy LD2410B default baudrate is often 256000; legacy SDAM TOF planned baudrate was 921600.")
    print("Bring up protocols with USB-TTL first, then consider CON3 UART migration after IO level is verified.")
    print("If permission is denied, add the user to dialout and log in again: sudo usermod -aG dialout $USER")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
