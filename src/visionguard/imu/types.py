from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class ImuSample:
    timestamp: float
    seq: int | None = None
    yaw_deg: float | None = None
    pitch_deg: float | None = None
    roll_deg: float | None = None
    ax_mps2: float | None = None
    ay_mps2: float | None = None
    az_mps2: float | None = None
    status: str = "UNKNOWN"
    source: str = "ESP32_BNO080_BRIDGE"
    raw_line: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ImuStatus:
    connected: bool = False
    port: str = "auto"
    baud: int = 115200
    samples: int = 0
    last_sample: ImuSample | None = None
    fps: float = 0.0
    error: str = ""
    yaw_zero_offset: float = 0.0
    pitch_zero_offset: float = 0.0
    roll_zero_offset: float = 0.0
    firmware_info: dict[str, Any] | None = None
    imu_addr: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["last_sample"] = self.last_sample.to_dict() if self.last_sample else None
        return data
