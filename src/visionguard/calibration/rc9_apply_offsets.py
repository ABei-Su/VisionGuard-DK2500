from __future__ import annotations

from typing import Any


def apply_h30_display_offsets(pitch: float | None, roll: float | None, yaw: float | None, calib: Any) -> tuple[float | None, float | None, float | None]:
    """Apply display-only H30 offsets.

    This does not modify raw sensor data, does not change fusion logic, and
    does not make yaw a safety input.
    """

    h30 = getattr(calib, "h30", calib.get("h30", {}) if isinstance(calib, dict) else {})
    pitch_offset = _get(h30, "pitch_offset_deg", 0.0)
    roll_offset = _get(h30, "roll_offset_deg", 0.0)
    yaw_ref = _get(h30, "yaw_reference_deg", 0.0)
    return (
        None if pitch is None else float(pitch) - pitch_offset,
        None if roll is None else float(roll) - roll_offset,
        None if yaw is None else _wrap_deg(float(yaw) - yaw_ref),
    )


def apply_lidar_display_yaw(angle_deg: float | None, calib: Any) -> float | None:
    """Apply display-only LiDAR yaw rotation.

    This does not modify raw LiDAR parsing, risk thresholds, TTC, or fusion.
    """

    if angle_deg is None:
        return None
    lidar = getattr(calib, "lidar", calib.get("lidar", {}) if isinstance(calib, dict) else {})
    return (float(angle_deg) + _get(lidar, "lidar_yaw_offset_deg", 0.0)) % 360.0


def _get(obj: Any, name: str, default: float) -> float:
    if isinstance(obj, dict):
        return float(obj.get(name, default) or default)
    return float(getattr(obj, name, default) or default)


def _wrap_deg(value: float) -> float:
    wrapped = (value + 180.0) % 360.0 - 180.0
    return 180.0 if wrapped == -180.0 else wrapped
