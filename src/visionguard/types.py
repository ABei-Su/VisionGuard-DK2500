from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass
class CameraFrame:
    source: str
    frame: np.ndarray
    timestamp: float
    width: int
    height: int
    fps: float

    @property
    def image(self) -> np.ndarray:
        return self.frame

    @property
    def timestamp_s(self) -> float:
        return self.timestamp


@dataclass
class ImuData:
    timestamp: float
    roll: float
    pitch: float
    yaw: float
    qw: float
    qx: float
    qy: float
    qz: float
    ax: float
    ay: float
    az: float
    gx: float
    gy: float
    gz: float

    @property
    def euler_deg(self) -> tuple[float, float, float]:
        return (self.roll, self.pitch, self.yaw)

    @property
    def quaternion(self) -> tuple[float, float, float, float]:
        return (self.qx, self.qy, self.qz, self.qw)

    @property
    def linear_accel_mps2(self) -> tuple[float, float, float]:
        return (self.ax, self.ay, self.az)

    @property
    def gyro_rps(self) -> tuple[float, float, float]:
        return (self.gx, self.gy, self.gz)


@dataclass
class TofData:
    timestamp: float
    distance_m: float | None
    distance_mm: int | None
    signal_strength: int | None
    valid: bool


@dataclass
class RadarData:
    timestamp: float
    human_present: bool
    moving_target: bool
    stationary_target: bool
    moving_distance_m: float | None
    stationary_distance_m: float | None
    moving_energy: int | None
    stationary_energy: int | None


@dataclass
class VoiceCommand:
    timestamp: float
    command: str | None
    confidence: float


@dataclass
class Detection:
    class_id: int
    class_name: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float
    distance_m: float | None = None

    @property
    def label(self) -> str:
        return self.class_name

    @property
    def bbox_xyxy(self) -> tuple[float, float, float, float]:
        return (self.x1, self.y1, self.x2, self.y2)


@dataclass
class SystemState:
    timestamp: float
    imu: ImuData | None = None
    tof: TofData | None = None
    radar: RadarData | None = None
    voice: VoiceCommand | None = None
    detections: list[Detection] = field(default_factory=list)
    risk_level: str = "SAFE"
    risk_reason: str = "No active hazards"
    ttc_s: float | None = None
    fps: float = 0.0
    extra: dict[str, Any] = field(default_factory=dict)
