from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from visionguard.gps.types import GpsStatus
from visionguard.imu_usb.types import UsbImuStatus


@dataclass
class NavigationState:
    imu_yaw: float | None = None
    imu_pitch: float | None = None
    imu_roll: float | None = None
    gps_speed_kmh: float | None = None
    gps_fix: bool = False
    gps_course: float | None = None
    motion_state: str = "UNKNOWN"
    helmet_tilt_state: str = "UNKNOWN"
    moving_state: str = "UNKNOWN"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_navigation_state(imu: UsbImuStatus | None, gps: GpsStatus | None) -> NavigationState:
    imu_sample = imu.last_sample if imu else None
    gps_sample = gps.last_sample if gps else None
    roll = imu_sample.roll_deg if imu_sample else None
    moving = _moving_state(gps_sample.speed_kmh if gps_sample else None, bool(gps and gps.fix_valid))
    tilt = "UNKNOWN"
    if roll is not None:
        if roll > 18:
            tilt = "TILT_RIGHT"
        elif roll < -18:
            tilt = "TILT_LEFT"
        else:
            tilt = "STABLE"
    motion = "UNKNOWN"
    if imu_sample and imu_sample.gyro_z_dps is not None:
        if imu_sample.gyro_z_dps > 18:
            motion = "TURNING_RIGHT"
        elif imu_sample.gyro_z_dps < -18:
            motion = "TURNING_LEFT"
        else:
            motion = "STABLE"
    return NavigationState(
        imu_yaw=imu_sample.yaw_deg if imu_sample else None,
        imu_pitch=imu_sample.pitch_deg if imu_sample else None,
        imu_roll=roll,
        gps_speed_kmh=gps_sample.speed_kmh if gps_sample else None,
        gps_fix=bool(gps and gps.fix_valid),
        gps_course=gps_sample.course_deg if gps_sample else None,
        motion_state=motion,
        helmet_tilt_state=tilt,
        moving_state=moving,
    )


def _moving_state(speed: float | None, fix_valid: bool) -> str:
    if not fix_valid or speed is None:
        return "UNKNOWN"
    if speed < 1:
        return "STOPPED"
    if speed < 8:
        return "SLOW"
    if speed <= 25:
        return "MOVING"
    return "FAST"
