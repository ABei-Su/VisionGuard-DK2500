from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import yaml
except Exception:  # pragma: no cover
    yaml = None

from visionguard.perception.pseudo_label_types import PseudoFrame, PseudoLabel
from visionguard.types import Detection


TRAINING_CLASSES = ["person", "bicycle", "motorcycle", "car", "bus", "truck", "dog", "cat", "traffic light", "stop sign"]
CAMERA_ROLES = {"front": "front", "left": "left", "right": "right"}


@dataclass
class PseudoLabelRules:
    thresholds: dict[str, float] = field(default_factory=lambda: {
        "person": 0.45,
        "bicycle": 0.45,
        "motorcycle": 0.45,
        "car": 0.50,
        "bus": 0.50,
        "truck": 0.50,
        "dog": 0.55,
        "cat": 0.55,
        "traffic light": 0.60,
        "stop sign": 0.60,
    })
    blocked: set[str] = field(default_factory=lambda: {
        "tv", "chair", "toilet", "keyboard", "laptop", "cup", "bottle", "book", "mouse",
        "remote", "couch", "bed", "dining table", "microwave", "oven", "refrigerator",
    })
    min_area_ratio: float = 0.002
    max_area_ratio: float = 0.85
    min_edge_margin_ratio: float = 0.002


def load_pseudo_label_rules(path: str | Path | None = None) -> PseudoLabelRules:
    rules = PseudoLabelRules()
    config_path = Path(path or "configs/pseudo_label_rules.yaml")
    if not config_path.is_absolute():
        config_path = Path.cwd() / config_path
    if not config_path.exists() or yaml is None:
        return rules
    data: dict[str, Any] = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    classes = data.get("classes", {})
    thresholds: dict[str, float] = {}
    for group in ("high_risk", "medium_risk"):
        values = classes.get(group, {})
        if isinstance(values, dict):
            thresholds.update({str(k): float(v) for k, v in values.items()})
    blocked = {str(item).strip() for item in classes.get("blocked", []) if str(item).strip()}
    geometry = data.get("geometry", {})
    return PseudoLabelRules(
        thresholds=thresholds or rules.thresholds,
        blocked=blocked or rules.blocked,
        min_area_ratio=float(geometry.get("min_area_ratio", rules.min_area_ratio)),
        max_area_ratio=float(geometry.get("max_area_ratio", rules.max_area_ratio)),
        min_edge_margin_ratio=float(geometry.get("min_edge_margin_ratio", rules.min_edge_margin_ratio)),
    )


class PseudoLabeler:
    def __init__(self, rules: PseudoLabelRules | None = None, *, source_model: str = "COCO_BASELINE_TEACHER") -> None:
        self.rules = rules or PseudoLabelRules()
        self.source_model = source_model
        self.training_class_to_id = {name: idx for idx, name in enumerate(TRAINING_CLASSES)}

    def build_frame(self, image_path: str, camera_key: str, width: int, height: int, detections: list[Detection]) -> PseudoFrame:
        frame = PseudoFrame(
            image_path=image_path,
            camera_key=camera_key,
            camera_role=CAMERA_ROLES.get(camera_key, camera_key),
            width=width,
            height=height,
        )
        for det in detections:
            label = self._label_for(det, camera_key, width, height)
            if label.accepted:
                frame.labels.append(label)
            else:
                frame.rejected.append(label)
        return frame

    def _label_for(self, det: Detection, camera_key: str, width: int, height: int) -> PseudoLabel:
        class_name = str(det.class_name)
        bbox_yolo = xyxy_to_yolo(det.x1, det.y1, det.x2, det.y2, width, height)
        area_ratio = max(0.0, det.x2 - det.x1) * max(0.0, det.y2 - det.y1) / max(1.0, width * height)
        accepted = True
        reason = "accepted"
        if class_name in self.rules.blocked:
            accepted = False
            reason = "blocked_class"
        elif class_name not in self.training_class_to_id:
            accepted = False
            reason = "not_riding_safety_class"
        elif det.confidence < self.rules.thresholds.get(class_name, 0.50):
            accepted = False
            reason = "low_confidence"
        elif area_ratio < self.rules.min_area_ratio:
            accepted = False
            reason = "bbox_too_small"
        elif area_ratio > self.rules.max_area_ratio:
            accepted = False
            reason = "bbox_too_large"
        elif _edge_tiny(det, width, height, self.rules.min_edge_margin_ratio):
            accepted = False
            reason = "edge_tiny_box"
        quality = min(100.0, max(0.0, det.confidence * 100.0 + (10.0 if accepted else 0.0)))
        return PseudoLabel(
            class_name=class_name,
            class_id=int(det.class_id),
            training_class_id=self.training_class_to_id.get(class_name, -1),
            confidence=float(det.confidence),
            bbox_xyxy=(float(det.x1), float(det.y1), float(det.x2), float(det.y2)),
            bbox_yolo=bbox_yolo,
            camera_role=CAMERA_ROLES.get(camera_key, camera_key),
            source_model=self.source_model,
            accepted=accepted,
            reason=reason,
            quality_score=quality,
        )


def xyxy_to_yolo(x1: float, y1: float, x2: float, y2: float, width: int, height: int) -> tuple[float, float, float, float]:
    bw = max(0.0, x2 - x1)
    bh = max(0.0, y2 - y1)
    cx = x1 + bw / 2.0
    cy = y1 + bh / 2.0
    return (cx / max(1, width), cy / max(1, height), bw / max(1, width), bh / max(1, height))


def _edge_tiny(det: Detection, width: int, height: int, margin_ratio: float) -> bool:
    margin_x = width * margin_ratio
    margin_y = height * margin_ratio
    box_w = max(0.0, det.x2 - det.x1)
    box_h = max(0.0, det.y2 - det.y1)
    touches_edge = det.x1 <= margin_x or det.y1 <= margin_y or det.x2 >= width - margin_x or det.y2 >= height - margin_y
    return touches_edge and (box_w * box_h) / max(1.0, width * height) < 0.006

