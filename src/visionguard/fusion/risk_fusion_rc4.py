from __future__ import annotations

from .navigation_state import NavigationState


def navigation_reason_suffix(nav: NavigationState) -> str:
    parts: list[str] = []
    if nav.moving_state in {"MOVING", "FAST"}:
        parts.append("moving with sensor monitoring")
    elif nav.moving_state == "STOPPED":
        parts.append("stationary platform")
    if nav.motion_state in {"TURNING_LEFT", "TURNING_RIGHT"}:
        parts.append(nav.motion_state.lower().replace("_", " "))
    if nav.helmet_tilt_state in {"TILT_LEFT", "TILT_RIGHT"}:
        parts.append("helmet tilt detected")
    return "; ".join(parts)
