from __future__ import annotations

from dataclasses import dataclass, field

from visionguard.types import Detection


@dataclass
class FilteredDetections:
    accepted: list[Detection] = field(default_factory=list)
    blocked_counts: dict[str, int] = field(default_factory=dict)
    hidden_counts: dict[str, int] = field(default_factory=dict)
    high_risk_count: int = 0
    medium_risk_count: int = 0
    debug_count: int = 0

    @property
    def blocked_total(self) -> int:
        return sum(self.blocked_counts.values())

    @property
    def hidden_total(self) -> int:
        return sum(self.hidden_counts.values())


@dataclass
class TrackedDetection:
    track_id: int
    camera_key: str
    class_id: int
    class_name: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float
    first_seen_time: float
    last_seen_time: float
    hits: int = 1
    stable: bool = False
    frame_width: int = 1
    frame_height: int = 1
    risk_level: str = "debug"

    @property
    def bbox_xyxy(self) -> tuple[float, float, float, float]:
        return (self.x1, self.y1, self.x2, self.y2)

    @property
    def area_ratio(self) -> float:
        area = max(0.0, self.x2 - self.x1) * max(0.0, self.y2 - self.y1)
        frame_area = max(1.0, float(self.frame_width) * float(self.frame_height))
        return area / frame_area

    @property
    def label(self) -> str:
        return f"{self.class_name}#{self.track_id} {self.confidence:.2f}"

    def to_detection(self) -> Detection:
        return Detection(
            self.class_id,
            self.class_name,
            self.confidence,
            self.x1,
            self.y1,
            self.x2,
            self.y2,
            None,
        )

