from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import yaml
except Exception:  # pragma: no cover - PyYAML exists in the project env, fallback kept for portability.
    yaml = None

from visionguard.perception.class_filter import DEFAULT_BLOCKED, DEFAULT_HIGH_RISK, DEFAULT_MEDIUM_RISK


@dataclass(frozen=True)
class SafetyClassConfig:
    high_risk: set[str] = field(default_factory=lambda: set(DEFAULT_HIGH_RISK))
    medium_risk: set[str] = field(default_factory=lambda: set(DEFAULT_MEDIUM_RISK))
    blocked: set[str] = field(default_factory=lambda: set(DEFAULT_BLOCKED))
    custom_training_classes: list[str] = field(default_factory=list)
    model_truth: str = "COCO_BASELINE"
    training_status: str = "NOT_YET"


def load_safety_class_config(path: str | Path | None = None) -> SafetyClassConfig:
    config_path = Path(path or "configs/safety_classes.yaml")
    if not config_path.is_absolute():
        config_path = Path.cwd() / config_path
    if not config_path.exists() or yaml is None:
        return SafetyClassConfig()

    data: dict[str, Any] = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    inference = data.get("inference_classes") or {}
    notes = data.get("notes") or {}
    return SafetyClassConfig(
        high_risk=_as_set(inference.get("high_risk"), DEFAULT_HIGH_RISK),
        medium_risk=_as_set(inference.get("medium_risk"), DEFAULT_MEDIUM_RISK),
        blocked=_as_set(inference.get("blocked"), DEFAULT_BLOCKED),
        custom_training_classes=[str(item) for item in data.get("custom_training_classes", [])],
        model_truth=str(notes.get("current_model", "COCO baseline with riding safety filter")),
        training_status=str(notes.get("training_status", "NOT_YET")),
    )


def _as_set(value: Any, fallback: set[str]) -> set[str]:
    if isinstance(value, str):
        parsed = {item.strip().lower() for item in value.split(",") if item.strip()}
    elif isinstance(value, (list, tuple, set)):
        parsed = {str(item).strip().lower() for item in value if str(item).strip()}
    else:
        parsed = set()
    return parsed or set(fallback)

