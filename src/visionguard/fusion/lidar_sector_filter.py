from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np

from visionguard.fusion.risk_fusion_v2 import LidarDistances
from visionguard.lidar.types import LidarPoint, LidarSectorSummary


@dataclass
class LidarSectorFilterConfig:
    percentile: float = 12.0
    smoothing_alpha: float = 0.6
    min_distance_mm: float = 250.0
    max_history: int = 8


class LidarSectorFilter:
    def __init__(self, config: LidarSectorFilterConfig | None = None) -> None:
        self.config = config or LidarSectorFilterConfig()
        self._history: dict[str, deque[float]] = {
            "nearest": deque(maxlen=self.config.max_history),
            "FRONT": deque(maxlen=self.config.max_history),
            "LEFT": deque(maxlen=self.config.max_history),
            "RIGHT": deque(maxlen=self.config.max_history),
            "BACK": deque(maxlen=self.config.max_history),
        }
        self._smooth: dict[str, float | None] = {key: None for key in self._history}

    def update(self, summary: LidarSectorSummary, points: list[LidarPoint] | None = None) -> LidarDistances:
        raw = {
            "nearest": _mm(summary.nearest_distance_m),
            "FRONT": self._sector_percentile(points, "FRONT") if points else _mm(summary.front_min_m),
            "LEFT": self._sector_percentile(points, "LEFT") if points else _mm(summary.left_min_m),
            "RIGHT": self._sector_percentile(points, "RIGHT") if points else _mm(summary.right_min_m),
            "BACK": self._sector_percentile(points, "BACK") if points else _mm(summary.rear_min_m),
        }
        for key, value in raw.items():
            if value is None or value < self.config.min_distance_mm:
                continue
            self._history[key].append(float(value))
            stable = float(np.percentile(np.asarray(self._history[key], dtype=np.float32), self.config.percentile))
            old = self._smooth.get(key)
            self._smooth[key] = stable if old is None else self.config.smoothing_alpha * old + (1.0 - self.config.smoothing_alpha) * stable

        sectors = {key: self._smooth.get(key) for key in ("FRONT", "LEFT", "RIGHT", "BACK")}
        valid = {key: value for key, value in sectors.items() if value is not None}
        active_sector = min(valid, key=valid.get) if valid else "UNKNOWN"
        sector_distance = valid.get(active_sector)
        nearest = self._smooth.get("nearest")
        if nearest is None and valid:
            nearest = min(valid.values())
        return LidarDistances(
            nearest_mm=nearest,
            front_mm=sectors["FRONT"],
            left_mm=sectors["LEFT"],
            right_mm=sectors["RIGHT"],
            back_mm=sectors["BACK"],
            active_sector=active_sector,
            sector_distance_mm=sector_distance,
        )

    def _sector_percentile(self, points: list[LidarPoint] | None, sector: str) -> float | None:
        if not points:
            return None
        distances: list[float] = []
        for point in points:
            if not point.valid or point.distance_m <= 0:
                continue
            angle = float(point.angle_deg) % 360.0
            if _angle_in_sector(angle, sector):
                mm = point.distance_m * 1000.0
                if mm >= self.config.min_distance_mm:
                    distances.append(mm)
        if not distances:
            return None
        return float(np.percentile(np.asarray(distances, dtype=np.float32), self.config.percentile))


def _angle_in_sector(angle: float, sector: str) -> bool:
    if sector == "FRONT":
        return angle >= 315.0 or angle < 45.0
    if sector == "LEFT":
        return 45.0 <= angle < 135.0
    if sector == "BACK":
        return 135.0 <= angle < 225.0
    if sector == "RIGHT":
        return 225.0 <= angle < 315.0
    return False


def _mm(value_m: float | None) -> float | None:
    return None if value_m is None else float(value_m) * 1000.0

