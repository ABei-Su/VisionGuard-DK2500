#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.config import load_config, setup_logging
from visionguard.imu.bno080 import BNO080

LOGGER = logging.getLogger("test_bno080")


def main() -> int:
    parser = argparse.ArgumentParser(description="Test BNO080/BNO085 IMU mock/real I2C framework.")
    parser.add_argument("--mode", choices=("mock", "real"), default=None)
    parser.add_argument("--mock", action="store_true", help="Compatibility alias for --mode mock")
    parser.add_argument("--real", action="store_true", help="Compatibility alias for --mode real")
    parser.add_argument("--bus", type=int, default=None, help="I2C bus number, e.g. 0 or 1")
    parser.add_argument("--address", default=None, help="I2C address, e.g. 0x4A or 0x4B")
    parser.add_argument("--frames", type=int, default=None)
    parser.add_argument("--samples", type=int, default=None, help="Compatibility alias for --frames")
    parser.add_argument("--duration", type=float, default=0.0)
    args = parser.parse_args()

    config = load_config()
    setup_logging(config)
    imu_cfg = dict(config.get("imu", {}))
    mode = args.mode or ("mock" if args.mock else "real" if args.real else str(imu_cfg.get("mode", "mock")))
    imu_cfg["mode"] = mode
    if args.bus is not None:
        imu_cfg["i2c_bus"] = args.bus
    if args.address is not None:
        imu_cfg["address_primary"] = int(str(args.address), 0)
    frames = args.frames if args.frames is not None else args.samples if args.samples is not None else 30

    LOGGER.info("BNO080/BNO085 test mode=%s bus=%s address=0x%02X fallback=0x%02X", mode, imu_cfg.get("i2c_bus"), int(imu_cfg.get("address_primary", 0x4B)), int(imu_cfg.get("address_fallback", 0x4A)))
    imu = BNO080(imu_cfg, mock=mode == "mock")
    imu.open()
    if mode == "real" and not imu.available:
        LOGGER.warning("BNO080/BNO085 real sensor is not available. Check 3.3V, GND, SDA/SCL, bus number, address 0x4A/0x4B, and I2C mode. Continuing with unavailable zero data.")
    start = time.time()
    try:
        for index in range(max(1, frames)):
            if args.duration > 0 and time.time() - start >= args.duration:
                break
            data = imu.read()
            LOGGER.info(
                "frame=%d mode=%s yaw_deg=%.2f pitch_deg=%.2f roll_deg=%.2f accel=(%.2f,%.2f,%.2f) gyro=(%.3f,%.3f,%.3f) quat=(%.3f,%.3f,%.3f,%.3f)",
                index,
                mode,
                data.yaw,
                data.pitch,
                data.roll,
                data.ax,
                data.ay,
                data.az,
                data.gx,
                data.gy,
                data.gz,
                data.qw,
                data.qx,
                data.qy,
                data.qz,
            )
            time.sleep(1.0 / max(1, int(imu_cfg.get("update_hz", 50))))
    finally:
        imu.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
