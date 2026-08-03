from __future__ import annotations

from typing import Any
import logging
import math
import shutil
import subprocess
import time

from visionguard.types import ImuData


LOGGER = logging.getLogger(__name__)


class BNO080:
    def __init__(self, config: dict[str, Any], mock: bool | None = None) -> None:
        self.config = config
        self.mode = str(config.get("mode", "mock" if mock else "real")).lower()
        self.mock = bool(mock if mock is not None else self.mode == "mock")
        self.interface = str(config.get("interface", "i2c"))
        self.i2c_bus = int(config.get("i2c_bus", config.get("bus", 1)))
        self.address_primary = int(config.get("address_primary", config.get("address", 0x4B)))
        self.address_fallback = int(config.get("address_fallback", config.get("fallback_address", 0x4A)))
        self.start_s = time.time()
        self.available = False
        self._sensor: Any | None = None

    def open(self) -> None:
        if self.mock:
            LOGGER.info("BNO080 opened in mock mode")
            return
        found = self.i2cdetect_check()
        if not found:
            LOGGER.warning("BNO080 not detected on I2C bus %s; returning unavailable zero data", self.i2c_bus)
            return
        try:
            import board
            import busio
            import adafruit_bno08x
            from adafruit_bno08x.i2c import BNO08X_I2C
        except ImportError:
            LOGGER.warning("Adafruit BNO08x library not installed; returning unavailable zero data")
            return
        i2c = busio.I2C(board.SCL, board.SDA)
        sensor = BNO08X_I2C(i2c, address=self.address_primary)
        sensor.enable_feature(adafruit_bno08x.BNO_REPORT_ROTATION_VECTOR)
        sensor.enable_feature(adafruit_bno08x.BNO_REPORT_LINEAR_ACCELERATION)
        sensor.enable_feature(adafruit_bno08x.BNO_REPORT_GYROSCOPE)
        self._sensor = sensor
        self.available = True
        LOGGER.info("BNO080 real sensor opened at 0x%02X", self.address_primary)

    def i2cdetect_check(self) -> bool:
        if shutil.which("i2cdetect") is None:
            LOGGER.warning("i2cdetect not found; install i2c-tools to scan the bus")
            return False
        result = subprocess.run(["i2cdetect", "-y", str(self.i2c_bus)], capture_output=True, text=True, check=False)
        output = result.stdout.lower()
        targets = (f"{self.address_primary:02x}", f"{self.address_fallback:02x}")
        found = any(addr in output for addr in targets)
        LOGGER.info("BNO080 I2C scan found=%s targets=%s", found, targets)
        return found

    def read(self) -> ImuData:
        if self.mock:
            return self._mock_reading()
        if self._sensor is None:
            return unavailable_reading()
        try:
            qx, qy, qz, qw = (float(v) for v in self._sensor.quaternion)
            roll, pitch, yaw = quaternion_to_euler_deg((qx, qy, qz, qw))
            ax, ay, az = (float(v) for v in self._sensor.linear_acceleration)
            gx, gy, gz = (float(v) for v in self._sensor.gyro)
            return ImuData(time.time(), roll, pitch, yaw, qw, qx, qy, qz, ax, ay, az, gx, gy, gz)
        except Exception as exc:
            LOGGER.warning("BNO080 read failed: %s", exc)
            return unavailable_reading()

    def close(self) -> None:
        self._sensor = None

    def _mock_reading(self) -> ImuData:
        t = time.time() - self.start_s
        phase = int(t // 8) % 3
        if phase == 0:
            yaw = 18.0 * math.sin(t * 0.7)
            pitch = 2.5 * math.sin(t * 1.2)
            roll = 1.5 * math.sin(t * 1.7)
        elif phase == 1:
            yaw = 35.0 * math.sin(t * 1.1)
            pitch = 5.0 * math.sin(t * 2.3)
            roll = 4.0 * math.sin(t * 2.0)
        else:
            yaw = 70.0 * math.tanh(math.sin(t * 1.8) * 2.0)
            pitch = 8.0 * math.sin(t * 3.3)
            roll = 9.0 * math.sin(t * 3.6)
        qx, qy, qz, qw = euler_deg_to_quaternion(roll, pitch, yaw)
        return ImuData(
            timestamp=time.time(),
            roll=roll,
            pitch=pitch,
            yaw=yaw,
            qw=qw,
            qx=qx,
            qy=qy,
            qz=qz,
            ax=0.15 * math.sin(t * 3.0),
            ay=0.08 * math.sin(t * 2.2),
            az=9.81 + 0.03 * math.sin(t * 8.0),
            gx=math.radians(roll) * 0.05,
            gy=math.radians(pitch) * 0.05,
            gz=math.radians(yaw) * 0.04,
        )


def unavailable_reading() -> ImuData:
    return ImuData(time.time(), 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)


def quaternion_to_euler_deg(q: tuple[float, float, float, float]) -> tuple[float, float, float]:
    x, y, z, w = q
    t0 = 2.0 * (w * x + y * z)
    t1 = 1.0 - 2.0 * (x * x + y * y)
    roll = math.atan2(t0, t1)
    t2 = 2.0 * (w * y - z * x)
    t2 = max(-1.0, min(1.0, t2))
    pitch = math.asin(t2)
    t3 = 2.0 * (w * z + x * y)
    t4 = 1.0 - 2.0 * (y * y + z * z)
    yaw = math.atan2(t3, t4)
    return (math.degrees(roll), math.degrees(pitch), math.degrees(yaw))


def euler_deg_to_quaternion(roll: float, pitch: float, yaw: float) -> tuple[float, float, float, float]:
    cr = math.cos(math.radians(roll) * 0.5)
    sr = math.sin(math.radians(roll) * 0.5)
    cp = math.cos(math.radians(pitch) * 0.5)
    sp = math.sin(math.radians(pitch) * 0.5)
    cy = math.cos(math.radians(yaw) * 0.5)
    sy = math.sin(math.radians(yaw) * 0.5)
    return (
        sr * cp * cy - cr * sp * sy,
        cr * sp * cy + sr * cp * sy,
        cr * cp * sy - sr * sp * cy,
        cr * cp * cy + sr * sp * sy,
    )
