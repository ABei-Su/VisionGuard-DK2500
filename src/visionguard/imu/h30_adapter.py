from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Any

from .h30_yis import DEFAULT_H30_YIS_BAUD, DEFAULT_H30_YIS_PORT, H30YisFrame, H30YisSerialReader


@dataclass
class H30Pose:
    timestamp: float
    pitch_deg: float | None
    roll_deg: float | None
    yaw_deg: float | None
    accel_xyz: tuple[float, float, float] | None
    gyro_xyz: tuple[float, float, float] | None
    quaternion: tuple[float, float, float, float] | None
    valid: bool
    checksum_ok: bool
    frame_id: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "frame_id": self.frame_id,
            "pitch_deg": self.pitch_deg,
            "roll_deg": self.roll_deg,
            "yaw_deg": self.yaw_deg,
            "accel_xyz": self.accel_xyz,
            "gyro_xyz": self.gyro_xyz,
            "quaternion": self.quaternion,
            "valid": self.valid,
            "checksum_ok": self.checksum_ok,
        }

    @property
    def accel_norm(self) -> float | None:
        return vector_norm(self.accel_xyz)

    @property
    def quat_norm(self) -> float | None:
        return vector_norm(self.quaternion)


class H30PoseAdapter:
    """Read-only pose adapter for H30 / Yesense frames.

    This adapter maps the already-decoded euler_raw fields to display-only pose:
    pitch=euler_raw[0], roll=euler_raw[1], yaw=euler_raw[2]. It does not write to
    the device and must not be used for safety decisions until mounting and yaw
    calibration are validated.
    """

    def __init__(self, port: str = DEFAULT_H30_YIS_PORT, baud: int = DEFAULT_H30_YIS_BAUD, timeout: float = 0.1) -> None:
        self.reader = H30YisSerialReader(port=port, baud=baud, timeout=timeout)

    def open(self) -> None:
        self.reader.open()

    def reset_input_buffer(self) -> None:
        self.reader.reset_input_buffer()

    def read_poses(self, frames: int, timeout_s: float = 5.0, settle_seconds: float = 0.5) -> list[H30Pose]:
        self.open()
        try:
            if settle_seconds > 0:
                time.sleep(settle_seconds)
            self.reset_input_buffer()
            raw_frames = self.reader.read_frames(max(1, int(frames)), timeout_s=max(0.1, timeout_s), chunk_size=67)
            return [pose_from_frame(frame) for frame in raw_frames]
        finally:
            self.close()

    def close(self) -> None:
        self.reader.close()


def pose_from_frame(frame: H30YisFrame) -> H30Pose:
    euler = frame.euler_raw
    valid = bool(frame.checksum_ok and euler is not None and frame.quaternion is not None)
    pitch = euler[0] if euler is not None else None
    roll = euler[1] if euler is not None else None
    yaw = wrap_deg(euler[2]) if euler is not None else None
    return H30Pose(
        timestamp=frame.timestamp,
        frame_id=frame.frame_id,
        pitch_deg=pitch,
        roll_deg=roll,
        yaw_deg=yaw,
        accel_xyz=frame.accel,
        gyro_xyz=frame.gyro,
        quaternion=frame.quaternion,
        valid=valid,
        checksum_ok=frame.checksum_ok,
    )


def wrap_deg(value: float) -> float:
    wrapped = (float(value) + 180.0) % 360.0 - 180.0
    if wrapped == -180.0:
        return 180.0
    return wrapped


def angle_diff_deg(a: float, b: float) -> float:
    """Return wrapped signed difference a-b in degrees."""
    return wrap_deg(float(a) - float(b))


def vector_norm(value: tuple[float, ...] | None) -> float | None:
    if value is None:
        return None
    return math.sqrt(sum(float(x) * float(x) for x in value))


__all__ = [
    "H30Pose",
    "H30PoseAdapter",
    "DEFAULT_H30_YIS_PORT",
    "DEFAULT_H30_YIS_BAUD",
    "angle_diff_deg",
    "pose_from_frame",
    "vector_norm",
    "wrap_deg",
]
