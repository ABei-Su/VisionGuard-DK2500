from __future__ import annotations

import math
import random
import statistics
import time

from visionguard.lidar.types import LidarPoint, LidarScan, LidarSectorSummary

SECTORS: dict[str, tuple[float, float]] = {
    "front": (-30.0, 30.0),
    "front_left": (30.0, 75.0),
    "left": (75.0, 135.0),
    "rear_left": (135.0, 180.0),
    "rear": (150.0, 210.0),
    "rear_right": (180.0, 225.0),
    "right": (225.0, 315.0),
    "front_right": (315.0, 30.0),
}

SCENARIOS = (
    "clear_room",
    "safe_cruise",
    "front_obstacle",
    "rear_approaching",
    "left_close",
    "right_close",
    "full_surround",
    "noisy_scan",
    "noisy_lidar",
    "invalid_scan",
    "partial_occlusion",
    "close_all_around",
    "front_person_close",
    "rear_left_vehicle_approaching",
    "rear_right_bicycle_approaching",
    "sudden_front_obstacle",
    "head_turn_left_blindspot",
    "voice_stop_command",
)


def generate_mock_scan(
    scenario: str = "clear_room",
    timestamp: float | None = None,
    points_per_scan: int = 360,
    scan_hz: float = 10.0,
    source: str = "tmini_plus_mock",
    mode: str = "mock",
    elapsed_s: float | None = None,
    seed: int | None = None,
    angle_offset_deg: float = 0.0,
) -> LidarScan:
    """Generate a repeatable 360 degree LiDAR scan.

    Angle convention: 0 deg front, 90 deg left, 180 deg rear, 270 deg right.
    """
    ts = time.time() if timestamp is None else timestamp
    t = ts if elapsed_s is None else elapsed_s
    scenario = _normalize_scenario(scenario)
    count = max(16, int(points_per_scan))
    step = 360.0 / count
    base_seed = int(t * 10) + sum(ord(ch) for ch in scenario)
    rng = random.Random(base_seed if seed is None else int(seed) + base_seed)
    points: list[LidarPoint] = []
    for idx in range(count):
        raw_angle = (idx * step) % 360.0
        angle = (raw_angle + angle_offset_deg) % 360.0
        base = 6.0 + 1.4 * (0.5 + 0.5 * math.sin(math.radians(raw_angle * 1.7) + t * 0.25))
        quality: float | int | None = 85
        valid = True
        distance = base

        if scenario in {"clear_room", "safe_cruise"}:
            distance = 4.5 + 3.0 * (0.5 + 0.5 * math.sin(math.radians(raw_angle * 2.1) + t * 0.17))
        elif scenario == "front_obstacle":
            close = max(0.75, 4.5 - 0.28 * t)
            distance = min(distance, _blob(raw_angle, 0.0, 28.0, close))
        elif scenario == "front_person_close":
            close = max(0.55, 4.8 - 0.35 * t)
            distance = min(distance, _blob(raw_angle, 0.0, 30.0, close))
        elif scenario == "rear_approaching":
            close = max(0.75, 5.5 - 0.25 * t)
            distance = min(distance, _blob(raw_angle, 180.0, 38.0, close))
        elif scenario == "rear_left_vehicle_approaching":
            close = max(0.85, 5.8 - 0.32 * t)
            distance = min(distance, _blob(raw_angle, 150.0, 30.0, close))
        elif scenario == "rear_right_bicycle_approaching":
            close = max(0.9, 5.2 - 0.28 * t)
            distance = min(distance, _blob(raw_angle, 210.0, 28.0, close))
        elif scenario in {"left_close", "head_turn_left_blindspot"}:
            distance = min(distance, _blob(raw_angle, 90.0, 34.0, 1.45 + 0.12 * math.sin(t)))
        elif scenario == "right_close":
            distance = min(distance, _blob(raw_angle, 270.0, 34.0, 1.45 + 0.12 * math.sin(t)))
        elif scenario == "sudden_front_obstacle":
            close = 5.8 if t < 2.0 else 0.65 + 0.08 * math.sin(t * 5.0)
            distance = min(distance, _blob(raw_angle, 0.0, 28.0, close))
        elif scenario == "full_surround":
            distance = min(distance, 2.2 + 0.4 * math.sin(math.radians(raw_angle * 3.0) + t))
        elif scenario == "close_all_around":
            distance = 0.85 + 0.35 * (0.5 + 0.5 * math.sin(math.radians(raw_angle * 4.0) + t))
        elif scenario in {"noisy_scan", "noisy_lidar"}:
            if idx % 9 == 0 or rng.random() < 0.08:
                valid = False
                distance = 0.0
                quality = 0
            else:
                distance += rng.uniform(-0.9, 0.9)
                quality = rng.randint(8, 95)
        elif scenario == "partial_occlusion":
            if 40.0 <= raw_angle <= 120.0 or 250.0 <= raw_angle <= 290.0:
                valid = False
                distance = 0.0
                quality = 0
        elif scenario == "invalid_scan":
            valid = False
            distance = 0.0
            quality = 0
        elif scenario == "voice_stop_command":
            distance = min(distance, _blob(raw_angle, 15.0, 26.0, 2.8))

        if valid:
            distance = max(0.05, min(12.0, distance + rng.uniform(-0.035, 0.035)))
        points.append(LidarPoint(angle_deg=angle, distance_m=distance, quality=quality, valid=valid))
    return LidarScan(timestamp=ts, points=points, scan_hz=scan_hz, source=source, mode=mode, angle_offset_deg=angle_offset_deg)


def summarize_scan(
    scan: LidarScan,
    *,
    angle_offset_deg: float | None = None,
    max_distance_m: float = 12.0,
    min_quality: float | None = None,
) -> LidarSectorSummary:
    offset = scan.angle_offset_deg if angle_offset_deg is None else float(angle_offset_deg)
    valid: list[LidarPoint] = []
    invalid_points = 0
    for point in scan.points:
        angle = (float(point.angle_deg) + (offset if angle_offset_deg is not None else 0.0)) % 360.0
        distance = float(point.distance_m) if _is_finite(point.distance_m) else math.nan
        quality_ok = True if min_quality is None or point.quality is None else float(point.quality) >= float(min_quality)
        if not point.valid or not math.isfinite(distance) or distance <= 0.0 or distance > max_distance_m or not quality_ok:
            invalid_points += 1
            continue
        valid.append(LidarPoint(angle, distance, point.quality, True))

    nearest = min(valid, key=lambda p: p.distance_m, default=None)
    sectors = {name: _sector_min(valid, *bounds) for name, bounds in SECTORS.items()}
    total = len(scan.points)
    return LidarSectorSummary(
        front_min_m=sectors["front"],
        front_left_min_m=sectors["front_left"],
        left_min_m=sectors["left"],
        rear_left_min_m=sectors["rear_left"],
        rear_min_m=sectors["rear"],
        rear_right_min_m=sectors["rear_right"],
        right_min_m=sectors["right"],
        front_right_min_m=sectors["front_right"],
        nearest_distance_m=None if nearest is None else nearest.distance_m,
        nearest_angle_deg=None if nearest is None else nearest.angle_deg,
        nearest_zone=None if nearest is None else zone_for_angle(nearest.angle_deg),
        valid_points=len(valid),
        invalid_points=invalid_points,
        coverage_ratio=0.0 if total <= 0 else len(valid) / total,
        source=scan.source,
        mode=scan.mode,
        angle_offset_deg=offset,
        sector_distances=sectors,
    )


def smooth_summary(
    summary: LidarSectorSummary,
    history: dict[str, list[float]],
    *,
    history_size: int = 5,
    smoothing_alpha: float | None = None,
) -> LidarSectorSummary:
    smoothed: dict[str, float | None] = {}
    for zone, value in summary.sector_distances.items():
        if value is None:
            smoothed[zone] = None
            continue
        samples = history.setdefault(zone, [])
        samples.append(float(value))
        del samples[:-max(1, int(history_size))]
        median = statistics.median(samples)
        if smoothing_alpha is None or len(samples) < 2:
            smoothed[zone] = median
        else:
            previous = samples[-2]
            alpha = max(0.0, min(1.0, float(smoothing_alpha)))
            smoothed[zone] = alpha * float(value) + (1.0 - alpha) * previous
    nearest_zone, nearest_value = _nearest_sector(smoothed)
    summary.front_min_m = smoothed.get("front")
    summary.front_left_min_m = smoothed.get("front_left")
    summary.left_min_m = smoothed.get("left")
    summary.rear_left_min_m = smoothed.get("rear_left")
    summary.rear_min_m = smoothed.get("rear")
    summary.rear_right_min_m = smoothed.get("rear_right")
    summary.right_min_m = smoothed.get("right")
    summary.front_right_min_m = smoothed.get("front_right")
    summary.sector_distances = smoothed
    if nearest_value is not None:
        summary.nearest_distance_m = nearest_value
        summary.nearest_zone = nearest_zone
        summary.nearest_angle_deg = _representative_angle(nearest_zone)
    return summary


def zone_for_angle(angle: float | None) -> str | None:
    if angle is None:
        return None
    a = angle % 360.0
    if a <= 30.0 or a >= 330.0:
        return "front"
    if 30.0 < a < 75.0:
        return "front_left"
    if 75.0 <= a < 135.0:
        return "left"
    if 135.0 <= a < 180.0:
        return "rear_left"
    if 180.0 <= a <= 225.0:
        return "rear_right"
    if 225.0 < a <= 315.0:
        return "right"
    return "front_right"


def _normalize_scenario(name: str) -> str:
    aliases = {
        "pedestrian_close": "front_person_close",
        "rear_vehicle_approaching": "rear_left_vehicle_approaching",
        "blind_spot_bicycle": "rear_right_bicycle_approaching",
        "sudden_obstacle": "sudden_front_obstacle",
    }
    return aliases.get(str(name or "clear_room"), str(name or "clear_room"))


def _blob(angle: float, center: float, half_width: float, distance: float) -> float:
    delta = abs(((angle - center + 180.0) % 360.0) - 180.0)
    if delta > half_width:
        return 99.0
    softness = 0.25 * (delta / max(1.0, half_width))
    return distance + softness


def _sector_min(points: list[LidarPoint], start: float, end: float) -> float | None:
    values = [p.distance_m for p in points if _in_sector(p.angle_deg, start, end)]
    return min(values) if values else None


def _in_sector(angle: float, start: float, end: float) -> bool:
    angle = angle % 360.0
    start = start % 360.0
    end = end % 360.0
    if start <= end:
        return start <= angle <= end
    return angle >= start or angle <= end


def _is_finite(value: object) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _nearest_sector(values: dict[str, float | None]) -> tuple[str | None, float | None]:
    valid = [(zone, value) for zone, value in values.items() if value is not None]
    if not valid:
        return None, None
    return min(valid, key=lambda item: float(item[1]))


def _representative_angle(zone: str | None) -> float | None:
    return {
        "front": 0.0,
        "front_left": 52.5,
        "left": 90.0,
        "rear_left": 157.5,
        "rear": 180.0,
        "rear_right": 202.5,
        "right": 270.0,
        "front_right": 337.5,
    }.get(zone or "")
