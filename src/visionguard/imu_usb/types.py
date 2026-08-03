from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class UsbImuSample:
    timestamp: float
    seq: int | None = None
    yaw_deg: float | None = None
    pitch_deg: float | None = None
    roll_deg: float | None = None
    gyro_x_dps: float | None = None
    gyro_y_dps: float | None = None
    gyro_z_dps: float | None = None
    accel_x_mps2: float | None = None
    accel_y_mps2: float | None = None
    accel_z_mps2: float | None = None
    mag_x: float | None = None
    mag_y: float | None = None
    mag_z: float | None = None
    temperature_c: float | None = None
    status: str = "UNKNOWN"
    protocol: str = "unknown"
    source_port: str = ""
    raw: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class UsbImuStatus:
    connected: bool = False
    port: str = "auto"
    by_id: str = ""
    baud: int | str = "auto"
    protocol: str = "auto"
    fps: float = 0.0
    samples: int = 0
    last_sample: UsbImuSample | None = None
    error: str = ""
    raw_bytes: int = 0
    unknown_frames: int = 0
    zero_offset_yaw: float = 0.0
    zero_offset_pitch: float = 0.0
    zero_offset_roll: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["last_sample"] = self.last_sample.to_dict() if self.last_sample else None
        return data
