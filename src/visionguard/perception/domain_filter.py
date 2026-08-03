from __future__ import annotations

from visionguard.perception.class_filter import ClassFilter, parse_class_csv
from visionguard.perception.safety_classes import SafetyClassConfig


def make_domain_filter(
    config: SafetyClassConfig,
    *,
    profile: str = "riding",
    yolo_conf: float = 0.35,
    safe_classes: str | None = None,
    medium_classes: str | None = None,
    blocked_classes: str | None = None,
) -> ClassFilter:
    return ClassFilter(
        profile=profile,
        safe_classes=parse_class_csv(safe_classes) or config.high_risk,
        medium_classes=parse_class_csv(medium_classes) or config.medium_risk,
        blocked_classes=parse_class_csv(blocked_classes) or config.blocked,
        default_conf=yolo_conf,
    )

