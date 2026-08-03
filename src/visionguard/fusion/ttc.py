from __future__ import annotations

import math


def estimate_relative_speed(prev_distance: float | None, curr_distance: float | None, dt: float | None) -> float | None:
    if prev_distance is None or curr_distance is None or dt is None:
        return None
    if dt <= 1e-6 or not math.isfinite(dt):
        return None
    if prev_distance < 0 or curr_distance < 0:
        return None
    speed = (prev_distance - curr_distance) / dt
    if not math.isfinite(speed):
        return None
    return speed


def compute_ttc(distance_m: float | None, relative_speed_mps: float | None) -> float | None:
    if distance_m is None or relative_speed_mps is None:
        return None
    if distance_m <= 0 or not math.isfinite(distance_m):
        return None
    if relative_speed_mps <= 1e-6 or not math.isfinite(relative_speed_mps):
        return None
    return distance_m / relative_speed_mps
