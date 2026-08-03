from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SpatialAwarenessState:
    timestamp: float
    risk_level: str = "SAFE"
    risk_score: float = 0.0
    stable_risk_level: str = "SAFE"
    raw_risk_level: str = "SAFE"
    riding_mode: str = "cruise"
    nearest_obstacle_distance_m: float | None = None
    nearest_obstacle_angle_deg: float | None = None
    nearest_obstacle_zone: str | None = None
    nearest_zone: str | None = None
    primary_threat_zone: str | None = None
    primary_threat_type: str | None = None
    recommended_action: str = "KEEP"
    front_clearance_m: float | None = None
    left_clearance_m: float | None = None
    right_clearance_m: float | None = None
    rear_clearance_m: float | None = None
    yolo_objects: list[str] = field(default_factory=list)
    yolo_primary_class: str | None = None
    imu_yaw: float | None = None
    imu_pitch: float | None = None
    imu_roll: float | None = None
    head_turning_direction: str | None = None
    voice_command: str | None = None
    emergency: bool = False
    alert_pattern: str = "off"
    reasons: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)
