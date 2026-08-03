from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class LidarPoint:
    angle_deg: float
    distance_m: float
    quality: float | int | None = None
    valid: bool = True

    @property
    def distance_mm(self) -> float:
        return self.distance_m * 1000.0


@dataclass
class LidarScan:
    timestamp: float
    points: list[LidarPoint]
    scan_hz: float | None = None
    source: str = "tmini_plus"
    mode: str = "mock"
    angle_offset_deg: float = 0.0
    packet_count: int = 0
    raw_bytes: int = 0


@dataclass
class LidarSectorSummary:
    front_min_m: float | None = None
    front_left_min_m: float | None = None
    left_min_m: float | None = None
    rear_left_min_m: float | None = None
    rear_min_m: float | None = None
    rear_right_min_m: float | None = None
    right_min_m: float | None = None
    front_right_min_m: float | None = None
    nearest_distance_m: float | None = None
    nearest_angle_deg: float | None = None
    nearest_zone: str | None = None
    valid_points: int = 0
    invalid_points: int = 0
    coverage_ratio: float = 0.0
    source: str = "tmini_plus"
    mode: str = "mock"
    angle_offset_deg: float = 0.0
    sector_distances: dict[str, float | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.sector_distances:
            self.sector_distances = {
                "front": self.front_min_m,
                "front_left": self.front_left_min_m,
                "left": self.left_min_m,
                "rear_left": self.rear_left_min_m,
                "rear": self.rear_min_m,
                "rear_right": self.rear_right_min_m,
                "right": self.right_min_m,
                "front_right": self.front_right_min_m,
            }

    def clearance_for_zone(self, zone: str) -> float | None:
        return self.sector_distances.get(zone)
