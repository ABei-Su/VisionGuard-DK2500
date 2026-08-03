from __future__ import annotations

from collections import deque
from dataclasses import dataclass


@dataclass
class TTCState:
    sector: str
    distance_mm: float | None = None
    speed_mm_s: float = 0.0
    ttc_sec: float | None = None
    samples: int = 0

    @property
    def approaching(self) -> bool:
        return self.speed_mm_s > 50.0 and self.ttc_sec is not None


class TTCEstimator:
    def __init__(self, *, history_sec: float = 3.0, min_points: int = 3, min_speed_mm_s: float = 50.0) -> None:
        self.history_sec = max(1.0, float(history_sec))
        self.min_points = max(2, int(min_points))
        self.min_speed_mm_s = float(min_speed_mm_s)
        self._history: dict[str, deque[tuple[float, float]]] = {
            "FRONT": deque(),
            "LEFT": deque(),
            "RIGHT": deque(),
            "BACK": deque(),
        }

    def update(self, sector_distances_mm: dict[str, float | None], now_s: float) -> dict[str, TTCState]:
        result: dict[str, TTCState] = {}
        for sector in ("FRONT", "LEFT", "RIGHT", "BACK"):
            distance = sector_distances_mm.get(sector)
            history = self._history[sector]
            if distance is not None and distance > 0:
                history.append((now_s, float(distance)))
            while history and now_s - history[0][0] > self.history_sec:
                history.popleft()
            result[sector] = self._estimate_sector(sector, history)
        return result

    def _estimate_sector(self, sector: str, history: deque[tuple[float, float]]) -> TTCState:
        if not history:
            return TTCState(sector=sector, samples=0)
        current_time, current_distance = history[-1]
        state = TTCState(sector=sector, distance_mm=current_distance, samples=len(history))
        if len(history) < self.min_points:
            return state
        old_time, old_distance = history[0]
        dt = max(1e-6, current_time - old_time)
        delta = old_distance - current_distance
        if abs(delta) < 30.0:
            return state
        speed = delta / dt
        state.speed_mm_s = speed
        if speed > self.min_speed_mm_s:
            state.ttc_sec = current_distance / speed
        return state


def best_ttc(ttc_by_sector: dict[str, TTCState]) -> TTCState | None:
    approaching = [state for state in ttc_by_sector.values() if state.ttc_sec is not None]
    if not approaching:
        return None
    return min(approaching, key=lambda state: state.ttc_sec if state.ttc_sec is not None else 999.0)

