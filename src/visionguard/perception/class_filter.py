from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable

from visionguard.perception.detection_types import FilteredDetections
from visionguard.types import Detection


class SafetyClassProfile(str, Enum):
    RIDING = "riding"
    INDOOR_DEBUG = "indoor_debug"
    ALL = "all"


DEFAULT_HIGH_RISK = {"person", "bicycle", "motorcycle", "car", "bus", "truck"}
DEFAULT_MEDIUM_RISK = {"dog", "cat", "traffic light", "stop sign"}
DEFAULT_BLOCKED = {
    "tv",
    "toilet",
    "chair",
    "couch",
    "bed",
    "dining table",
    "laptop",
    "keyboard",
    "mouse",
    "remote",
    "book",
    "cup",
    "bottle",
    "bowl",
    "sink",
    "refrigerator",
    "oven",
    "microwave",
    "potted plant",
    "cell phone",
    "handbag",
    "backpack",
    "umbrella",
}

CLASS_CONF_THRESHOLDS = {
    "person": 0.35,
    "bicycle": 0.35,
    "motorcycle": 0.35,
    "car": 0.40,
    "bus": 0.40,
    "truck": 0.40,
    "dog": 0.45,
    "cat": 0.45,
    "traffic light": 0.50,
    "stop sign": 0.50,
}


@dataclass(frozen=True)
class ClassDecision:
    show: bool
    risk_level: str
    reason: str


def parse_class_csv(value: str | Iterable[str] | None) -> set[str]:
    if value is None:
        return set()
    if isinstance(value, str):
        return {item.strip().lower() for item in value.split(",") if item.strip()}
    return {str(item).strip().lower() for item in value if str(item).strip()}


class ClassFilter:
    def __init__(
        self,
        *,
        profile: str = "riding",
        safe_classes: str | Iterable[str] | None = None,
        medium_classes: str | Iterable[str] | None = None,
        blocked_classes: str | Iterable[str] | None = None,
        default_conf: float = 0.35,
    ) -> None:
        self.profile = SafetyClassProfile(profile)
        self.high_risk = parse_class_csv(safe_classes) or set(DEFAULT_HIGH_RISK)
        self.medium_risk = parse_class_csv(medium_classes) or set(DEFAULT_MEDIUM_RISK)
        self.blocked = parse_class_csv(blocked_classes) or set(DEFAULT_BLOCKED)
        self.default_conf = float(default_conf)

    def filter(self, detections: list[Detection], *, limit: int = 20) -> FilteredDetections:
        result = FilteredDetections()
        accepted: list[Detection] = []
        for det in detections:
            name = _norm(det.class_name)
            threshold = max(self.default_conf, CLASS_CONF_THRESHOLDS.get(name, self.default_conf))
            if det.confidence < threshold:
                _bump(result.hidden_counts, name or "unknown")
                continue

            decision = self.decide(name)
            if not decision.show:
                if decision.reason == "blocked":
                    _bump(result.blocked_counts, name)
                else:
                    _bump(result.hidden_counts, name or "unknown")
                continue

            accepted.append(det)
            if decision.risk_level == "high":
                result.high_risk_count += 1
            elif decision.risk_level == "medium":
                result.medium_risk_count += 1
            else:
                result.debug_count += 1

        accepted.sort(key=lambda item: item.confidence, reverse=True)
        result.accepted = accepted[:limit]
        return result

    def decide(self, class_name: str) -> ClassDecision:
        name = _norm(class_name)
        if name in self.high_risk:
            return ClassDecision(True, "high", "high_risk")
        if name in self.medium_risk:
            return ClassDecision(True, "medium", "medium_risk")
        if self.profile == SafetyClassProfile.ALL:
            risk = "blocked_debug" if name in self.blocked else "debug"
            return ClassDecision(True, risk, "debug_all_classes")
        if name in self.blocked:
            return ClassDecision(False, "blocked", "blocked")
        if self.profile == SafetyClassProfile.INDOOR_DEBUG:
            return ClassDecision(True, "debug", "indoor_debug")
        return ClassDecision(False, "hidden", "not_riding_relevant")

    def risk_level(self, class_name: str) -> str:
        return self.decide(class_name).risk_level

    def is_high_risk(self, class_name: str) -> bool:
        return _norm(class_name) in self.high_risk

    def is_medium_risk(self, class_name: str) -> bool:
        return _norm(class_name) in self.medium_risk


def _norm(value: str) -> str:
    return str(value or "").strip().lower()


def _bump(counts: dict[str, int], key: str) -> None:
    counts[key] = counts.get(key, 0) + 1

