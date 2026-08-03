from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any

from .navigation_state import NavigationState

STATUS_MESSAGES = {
    "SAFE": "Environment clear. Continue monitoring.",
    "WARNING": "Obstacle approaching. Please slow down and keep awareness.",
    "DANGER": "Immediate hazard detected. Brake or avoid now.",
    "UNKNOWN": "Sensor data incomplete. Check device connection.",
}
ACTIONS = {
    "SAFE": "CONTINUE MONITORING",
    "WARNING": "SLOW DOWN / CHECK AWARENESS",
    "DANGER": "BRAKE / AVOID NOW",
    "UNKNOWN": "CHECK SENSOR CONNECTION",
}


@dataclass
class RiskDecisionRC45:
    status: str
    score: int
    level: str
    action: str
    reason_short: str
    reason_detail: str
    active_sector: str = "UNKNOWN"
    object_summary: str = "none"
    distance_summary: str = "n/a"
    ttc_summary: str = "n/a"
    nav_summary: str = "unknown"
    sensor_health: str = "DEGRADED"
    display_message: str = ""
    debug_reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class RiskTextStabilizer:
    def __init__(self, danger_hold_sec: float = 0.8, warning_hold_sec: float = 0.5, safe_recover_sec: float = 0.6) -> None:
        self.danger_hold_sec = danger_hold_sec
        self.warning_hold_sec = warning_hold_sec
        self.safe_recover_sec = safe_recover_sec
        self.last_status = "UNKNOWN"
        self.last_change = time.monotonic()
        self.safe_since: float | None = None

    def stabilize(self, status: str) -> str:
        now = time.monotonic()
        if status == self.last_status:
            if status == "SAFE" and self.safe_since is None:
                self.safe_since = now
            return status
        if self.last_status == "DANGER" and now - self.last_change < self.danger_hold_sec:
            return self.last_status
        if self.last_status == "WARNING" and now - self.last_change < self.warning_hold_sec:
            return self.last_status
        if status == "SAFE":
            if self.safe_since is None:
                self.safe_since = now
                return self.last_status
            if now - self.safe_since < self.safe_recover_sec:
                return self.last_status
        else:
            self.safe_since = None
        self.last_status = status
        self.last_change = now
        return status


def build_display_message(
    status: str,
    score: int = 0,
    action: str | None = None,
    reason: str = "",
    active_sector: str = "UNKNOWN",
    object_summary: str = "none",
    distance_summary: str = "n/a",
    ttc_summary: str = "n/a",
    nav_state: NavigationState | None = None,
    sensor_health: str = "DEGRADED",
) -> RiskDecisionRC45:
    clean_status = status if status in STATUS_MESSAGES else "UNKNOWN"
    nav_summary = _nav_summary(nav_state)
    reason_short = _clean_reason(clean_status, reason)
    detail = STATUS_MESSAGES[clean_status]
    if reason_short:
        detail = f"{detail} {reason_short}"
    if nav_state:
        if nav_state.moving_state in {"MOVING", "FAST"} and clean_status in {"WARNING", "DANGER"}:
            detail += " Platform is moving; keep extra clearance."
        if nav_state.helmet_tilt_state in {"TILT_LEFT", "TILT_RIGHT"}:
            detail += " Helmet tilt detected."
        if nav_state.motion_state in {"TURNING_LEFT", "TURNING_RIGHT"}:
            detail += f" Rider {nav_state.motion_state.lower().replace('_', ' ')}."
    return RiskDecisionRC45(
        status=clean_status,
        score=int(score or 0),
        level=clean_status,
        action=action or ACTIONS[clean_status],
        reason_short=reason_short or STATUS_MESSAGES[clean_status],
        reason_detail=detail,
        active_sector=active_sector or "UNKNOWN",
        object_summary=object_summary or "none",
        distance_summary=distance_summary or "n/a",
        ttc_summary=ttc_summary or "n/a",
        nav_summary=nav_summary,
        sensor_health=sensor_health,
        display_message=f"STATUS: {clean_status} | ACTION: {action or ACTIONS[clean_status]}",
        debug_reasons=[reason] if reason else [],
    )


def _clean_reason(status: str, reason: str) -> str:
    text = (reason or "").strip()
    if not text:
        return ""
    replacements = {
        "LiDAR close obstacle": "Close obstacle detected in active sector.",
        "close obstacle with visual target": "Close obstacle detected with visual target.",
        "medium risk object": "Visual object noted for awareness.",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text


def _nav_summary(nav: NavigationState | None) -> str:
    if nav is None:
        return "unknown"
    parts = [nav.moving_state]
    if nav.motion_state != "UNKNOWN":
        parts.append(nav.motion_state)
    if nav.helmet_tilt_state not in {"UNKNOWN", "STABLE"}:
        parts.append(nav.helmet_tilt_state)
    return " / ".join(parts)
