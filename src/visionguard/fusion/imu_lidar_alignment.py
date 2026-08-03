from __future__ import annotations

import time
from dataclasses import asdict, dataclass

from visionguard.imu.imu_filter import FilteredImuState


@dataclass
class ImuLidarAlignmentState:
    timestamp: float
    corrected_heading: float | None = None
    imu_heading_deg: float | None = None
    imu_pitch_deg: float | None = None
    imu_roll_deg: float | None = None
    lidar_angle_offset_suggestion: float | None = None
    motion_state: str = "UNKNOWN"
    heading_rate_dps: float = 0.0
    helmet_tilt: str = "NONE"

    def to_dict(self) -> dict:
        return asdict(self)


class ImuLidarAlignment:
    def __init__(self, turn_rate_dps: float = 25.0, roll_tilt_deg: float = 18.0, pitch_tilt_deg: float = 20.0) -> None:
        self.turn_rate_dps = float(turn_rate_dps)
        self.roll_tilt_deg = float(roll_tilt_deg)
        self.pitch_tilt_deg = float(pitch_tilt_deg)
        self.last_time: float | None = None
        self.last_yaw: float | None = None

    def update(self, imu: FilteredImuState | None, lidar_angle_offset_deg: float = 0.0, now: float | None = None) -> ImuLidarAlignmentState:
        now = time.time() if now is None else now
        if imu is None or not imu.valid or imu.yaw_deg is None:
            return ImuLidarAlignmentState(timestamp=now, motion_state="UNKNOWN")
        rate = 0.0
        if self.last_time is not None and self.last_yaw is not None:
            dt = max(1e-6, now - self.last_time)
            delta = _angle_delta(imu.yaw_deg, self.last_yaw)
            rate = delta / dt
        self.last_time = now
        self.last_yaw = imu.yaw_deg
        motion = "STABLE"
        if rate > self.turn_rate_dps:
            motion = "TURNING_RIGHT"
        elif rate < -self.turn_rate_dps:
            motion = "TURNING_LEFT"
        roll = imu.roll_deg or 0.0
        pitch = imu.pitch_deg or 0.0
        tilt = "NONE"
        if roll > self.roll_tilt_deg:
            tilt = "TILT_RIGHT"
            motion = tilt if motion == "STABLE" else motion
        elif roll < -self.roll_tilt_deg:
            tilt = "TILT_LEFT"
            motion = tilt if motion == "STABLE" else motion
        elif pitch > self.pitch_tilt_deg:
            tilt = "HEAD_UP"
        elif pitch < -self.pitch_tilt_deg:
            tilt = "HEAD_DOWN"
        corrected = _wrap(imu.yaw_deg + lidar_angle_offset_deg)
        return ImuLidarAlignmentState(
            timestamp=now,
            corrected_heading=corrected,
            imu_heading_deg=imu.yaw_deg,
            imu_pitch_deg=imu.pitch_deg,
            imu_roll_deg=imu.roll_deg,
            lidar_angle_offset_suggestion=None,
            motion_state=motion,
            heading_rate_dps=rate,
            helmet_tilt=tilt,
        )


def _angle_delta(new: float, old: float) -> float:
    delta = new - old
    while delta <= -180.0:
        delta += 360.0
    while delta > 180.0:
        delta -= 360.0
    return delta


def _wrap(value: float) -> float:
    while value <= -180.0:
        value += 360.0
    while value > 180.0:
        value -= 360.0
    return value
