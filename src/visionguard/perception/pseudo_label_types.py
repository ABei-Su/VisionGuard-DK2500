from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class PseudoLabel:
    class_name: str
    class_id: int
    training_class_id: int
    confidence: float
    bbox_xyxy: tuple[float, float, float, float]
    bbox_yolo: tuple[float, float, float, float]
    camera_role: str
    source_model: str
    accepted: bool
    reason: str
    quality_score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def yolo_line(self) -> str:
        x, y, w, h = self.bbox_yolo
        return f"{self.training_class_id} {x:.6f} {y:.6f} {w:.6f} {h:.6f}"


@dataclass
class PseudoFrame:
    image_path: str
    camera_key: str
    camera_role: str
    width: int
    height: int
    labels: list[PseudoLabel] = field(default_factory=list)
    rejected: list[PseudoLabel] = field(default_factory=list)

    def accepted_labels(self) -> list[PseudoLabel]:
        return [label for label in self.labels if label.accepted]

