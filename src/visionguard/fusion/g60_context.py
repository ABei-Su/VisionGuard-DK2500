from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class G60ContextResult:
    g60_available: bool
    g60_fix_valid: bool
    g60_context_status: str
    g60_context_score: float
    g60_context_reason: str
    speed_mps: float | None
    speed_bucket: str
    fix_quality: int | None
    hdop: float | None
    num_satellites: int | None
    satellites_in_view: int | None
    fusion_allowed: bool
    alert_allowed: bool
    location_allowed: bool
    yaw_or_course_display_only: bool = True


def evaluate_g60_context(
    state: Any | None,
    *,
    enable_g60_context: bool,
    enable_g60_fusion: bool,
    enable_g60_alerts: bool,
    min_satellites: int = 4,
    max_hdop: float = 4.0,
) -> G60ContextResult:
    if not enable_g60_context:
        return _result(False, False, "OFF", 0.0, "G60_CONTEXT_OFF", None, "UNKNOWN", None, None, None, None, False, False, False)
    if state is None or not getattr(state, "serial_opened", False):
        return _result(False, False, "UNAVAILABLE", 0.0, "G60_UNAVAILABLE", None, "UNKNOWN", None, None, None, None, False, bool(enable_g60_alerts), False)
    if getattr(state, "stale", False):
        return _result(True, False, "STALE", 0.0, "G60_STALE", getattr(state, "speed_mps", None), "UNKNOWN", getattr(state, "fix_quality", None), getattr(state, "hdop", None), getattr(state, "num_satellites", None), getattr(state, "satellites_in_view", None), False, bool(enable_g60_alerts), False)
    if not getattr(state, "fix_valid", False):
        return _result(True, False, "NO_FIX", 0.0, "G60_NO_FIX", None, "UNKNOWN", getattr(state, "fix_quality", None), getattr(state, "hdop", None), getattr(state, "num_satellites", None), getattr(state, "satellites_in_view", None), False, bool(enable_g60_alerts), False)
    sats = getattr(state, "num_satellites", None)
    hdop = getattr(state, "hdop", None)
    poor = (sats is not None and sats < int(min_satellites)) or (hdop is not None and hdop > float(max_hdop))
    speed = getattr(state, "speed_mps", None)
    bucket = speed_bucket(speed)
    if poor:
        return _result(True, True, "FIX_POOR", 0.0, "G60_FIX_POOR", speed, bucket, getattr(state, "fix_quality", None), hdop, sats, getattr(state, "satellites_in_view", None), False, bool(enable_g60_alerts), True)
    score = 0.0
    status = "FIX_OK"
    reason = "G60_FIX_OK"
    if bucket == "MOVING":
        score, status, reason = 0.05, "SPEED_CONTEXT", "G60_MOVING_CONTEXT"
    elif bucket == "FAST":
        score, status, reason = 0.10, "SPEED_CONTEXT", "G60_FAST_CONTEXT"
    return _result(True, True, status, score, reason, speed, bucket, getattr(state, "fix_quality", None), hdop, sats, getattr(state, "satellites_in_view", None), bool(enable_g60_fusion), bool(enable_g60_alerts), True)


def speed_bucket(speed_mps: float | None) -> str:
    if speed_mps is None:
        return "UNKNOWN"
    speed = float(speed_mps)
    if speed < 0.5:
        return "STOPPED"
    if speed < 2.0:
        return "WALKING"
    if speed < 6.0:
        return "MOVING"
    return "FAST"


def _result(*args):
    return G60ContextResult(*args)
