from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class GpsSample:
    timestamp: float
    utc_time: str = ""
    latitude: float | None = None
    longitude: float | None = None
    altitude_m: float | None = None
    speed_kmh: float | None = None
    course_deg: float | None = None
    fix_quality: int | None = None
    fix_valid: bool = False
    satellites: int | None = None
    hdop: float | None = None
    vdop: float | None = None
    pdop: float | None = None
    protocol: str = "nmea"
    source_port: str = ""
    raw_sentence: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class GpsStatus:
    connected: bool = False
    port: str = "auto"
    by_id: str = ""
    baud: int | str = "auto"
    protocol: str = "auto"
    fps: float = 0.0
    samples: int = 0
    last_sample: GpsSample | None = None
    fix_valid: bool = False
    satellites: int | None = None
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["last_sample"] = self.last_sample.to_dict() if self.last_sample else None
        return data
