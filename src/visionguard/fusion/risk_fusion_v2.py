from __future__ import annotations

from dataclasses import dataclass, field

from visionguard.fusion.ttc_estimator import TTCState, best_ttc
from visionguard.perception.detection_types import FilteredDetections, TrackedDetection


STATUS_ORDER = {"UNKNOWN": 0, "SAFE": 1, "WARNING": 2, "DANGER": 3}
CAMERA_SECTOR = {"front": "FRONT", "left": "LEFT", "right": "RIGHT"}
SECTOR_CAMERAS = {
    "FRONT": {"front"},
    "LEFT": {"left"},
    "RIGHT": {"right"},
    "BACK": {"left", "right"},
    "UNKNOWN": set(),
}


@dataclass
class LidarDistances:
    nearest_mm: float | None = None
    front_mm: float | None = None
    left_mm: float | None = None
    right_mm: float | None = None
    back_mm: float | None = None
    active_sector: str = "UNKNOWN"
    sector_distance_mm: float | None = None

    @property
    def sector_map(self) -> dict[str, float | None]:
        return {
            "FRONT": self.front_mm,
            "LEFT": self.left_mm,
            "RIGHT": self.right_mm,
            "BACK": self.back_mm,
        }


@dataclass
class RiskStateV2:
    status: str = "UNKNOWN"
    risk_score: int = 20
    reason: str = "sensor waiting"
    action: str = "SENSOR CHECK"
    active_sector: str = "UNKNOWN"
    object_summary: str = "none"
    object_detected: bool = False
    ttc_summary: str = "none"
    lidar_summary: str = "LiDAR waiting"
    debug: dict[str, object] = field(default_factory=dict)


class LidarDistanceSmoother:
    def __init__(self, *, alpha: float = 0.6) -> None:
        self.alpha = min(0.95, max(0.0, float(alpha)))
        self._values: dict[str, float | None] = {
            "nearest": None,
            "FRONT": None,
            "LEFT": None,
            "RIGHT": None,
            "BACK": None,
        }

    def update(self, raw_mm: dict[str, float | None]) -> LidarDistances:
        for key in ("nearest", "FRONT", "LEFT", "RIGHT", "BACK"):
            value = raw_mm.get(key)
            if value is None:
                continue
            old = self._values.get(key)
            self._values[key] = float(value) if old is None else self.alpha * old + (1.0 - self.alpha) * float(value)

        sectors = {key: self._values.get(key) for key in ("FRONT", "LEFT", "RIGHT", "BACK")}
        valid = {key: value for key, value in sectors.items() if value is not None}
        active_sector = min(valid, key=valid.get) if valid else "UNKNOWN"
        sector_distance = valid.get(active_sector)
        nearest = self._values.get("nearest")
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


class RiskFusionV2:
    def __init__(
        self,
        *,
        high_risk_classes: set[str],
        medium_risk_classes: set[str],
        warn_mm: float,
        danger_mm: float,
        critical_mm: float,
        ttc_warning_sec: float,
        ttc_danger_sec: float,
        sector_filter: bool = True,
    ) -> None:
        self.high_risk_classes = {item.lower() for item in high_risk_classes}
        self.medium_risk_classes = {item.lower() for item in medium_risk_classes}
        self.warn_mm = float(warn_mm)
        self.danger_mm = float(danger_mm)
        self.critical_mm = float(critical_mm)
        self.ttc_warning_sec = float(ttc_warning_sec)
        self.ttc_danger_sec = float(ttc_danger_sec)
        self.sector_filter = bool(sector_filter)
        self._smoothed_score: float | None = None
        self._last_status = "UNKNOWN"
        self._last_change_s = 0.0
        self._held_state: RiskStateV2 | None = None

    def update(
        self,
        *,
        lidar: LidarDistances,
        ttc_by_sector: dict[str, TTCState],
        stable_tracks: dict[str, list[TrackedDetection]],
        filter_results: dict[str, FilteredDetections],
        now_s: float,
    ) -> RiskStateV2:
        base_status, score, reason = self._lidar_base(lidar.nearest_mm)
        status = base_status
        object_tracks = self._high_risk_tracks(stable_tracks)
        medium_tracks = self._medium_risk_tracks(stable_tracks)
        object_detected = bool(object_tracks)
        object_summary = self._object_summary(object_tracks, medium_tracks)
        sector_object = self._sector_has_high_object(lidar.active_sector, object_tracks)

        ttc = best_ttc(ttc_by_sector)
        ttc_summary = _ttc_summary(ttc)
        if ttc and ttc.ttc_sec is not None:
            if ttc.ttc_sec <= self.ttc_danger_sec:
                status = _max_status(status, "DANGER")
                score = max(score, 90)
                reason = f"rapidly approaching object in {ttc.sector}"
            elif ttc.ttc_sec <= self.ttc_warning_sec:
                status = _max_status(status, "WARNING")
                score = max(score, 70)
                reason = f"object approaching in {ttc.sector}"

        if base_status == "DANGER":
            if object_detected:
                reason = "close obstacle with visual target"
                score = max(score, 95)
            else:
                reason = "LiDAR close obstacle"
                score = max(score, 88)
        elif base_status == "WARNING":
            if sector_object:
                status = "DANGER"
                reason = "object in warning range"
                score = max(score, 88)
            elif object_detected:
                reason = "LiDAR warning distance with visual target"
                score = max(score, 70)
            else:
                reason = "LiDAR warning distance"
                score = max(score, 60)
        elif base_status == "SAFE":
            front_large = any(track.camera_key == "front" and track.area_ratio >= 0.10 for track in object_tracks)
            if front_large:
                status = _max_status(status, "WARNING")
                reason = "visual target ahead, distance safe"
                score = max(score, 65)
            elif object_detected:
                reason = "visual target detected, distance safe"
                score = max(score, 35)
        else:
            if object_detected:
                status = "WARNING"
                reason = "visual target detected, distance unavailable"
                score = max(score, 58)

        if medium_tracks and base_status in {"WARNING", "DANGER"} and not object_detected:
            reason = f"{reason} + medium risk object"
            score = max(score, 62 if base_status == "WARNING" else 88)

        score = self._smooth_score(score)
        state = RiskStateV2(
            status=status,
            risk_score=score,
            reason=reason,
            action=_action_for(status),
            active_sector=lidar.active_sector,
            object_summary=object_summary,
            object_detected=object_detected,
            ttc_summary=ttc_summary,
            lidar_summary=_lidar_summary(lidar),
            debug={
                "base_status": base_status,
                "stable_high_tracks": len(object_tracks),
                "stable_medium_tracks": len(medium_tracks),
                "blocked_count": sum(result.blocked_total for result in filter_results.values()),
            },
        )
        return self._hold_state(state, now_s)

    def _lidar_base(self, nearest_mm: float | None) -> tuple[str, int, str]:
        if nearest_mm is None:
            return "UNKNOWN", 20, "LiDAR waiting"
        if nearest_mm <= self.critical_mm:
            return "DANGER", 95, "critical LiDAR distance"
        if nearest_mm <= self.danger_mm:
            return "DANGER", 85, "LiDAR danger distance"
        if nearest_mm <= self.warn_mm:
            return "WARNING", 60, "LiDAR warning distance"
        return "SAFE", 20, "route clear"

    def _high_risk_tracks(self, tracks: dict[str, list[TrackedDetection]]) -> list[TrackedDetection]:
        return sorted(
            [track for values in tracks.values() for track in values if track.class_name.lower() in self.high_risk_classes],
            key=lambda track: track.confidence,
            reverse=True,
        )

    def _medium_risk_tracks(self, tracks: dict[str, list[TrackedDetection]]) -> list[TrackedDetection]:
        return sorted(
            [track for values in tracks.values() for track in values if track.class_name.lower() in self.medium_risk_classes],
            key=lambda track: track.confidence,
            reverse=True,
        )

    def _object_summary(self, high_tracks: list[TrackedDetection], medium_tracks: list[TrackedDetection]) -> str:
        tracks = high_tracks or medium_tracks
        if not tracks:
            return "none"
        track = tracks[0]
        sector = CAMERA_SECTOR.get(track.camera_key, track.camera_key.upper())
        return f"{track.class_name} {sector} {track.confidence:.2f} #{track.track_id}"

    def _sector_has_high_object(self, sector: str, tracks: list[TrackedDetection]) -> bool:
        if not tracks:
            return False
        if not self.sector_filter:
            return True
        cameras = SECTOR_CAMERAS.get(sector, set())
        return any(track.camera_key in cameras for track in tracks)

    def _smooth_score(self, score: int) -> int:
        if self._smoothed_score is None:
            self._smoothed_score = float(score)
        else:
            self._smoothed_score = 0.7 * self._smoothed_score + 0.3 * float(score)
        return int(round(max(0.0, min(100.0, self._smoothed_score))))

    def _hold_state(self, state: RiskStateV2, now_s: float) -> RiskStateV2:
        if self._held_state is None:
            self._held_state = state
            self._last_status = state.status
            self._last_change_s = now_s
            return state
        if self._last_status == "DANGER" and state.status != "DANGER" and now_s - self._last_change_s < 0.8:
            held = self._held_state
            held.risk_score = max(held.risk_score, state.risk_score)
            return held
        if self._last_status == "WARNING" and state.status in {"SAFE", "UNKNOWN"} and now_s - self._last_change_s < 0.5:
            held = self._held_state
            held.risk_score = max(held.risk_score, state.risk_score)
            return held
        if state.status != self._last_status:
            self._last_status = state.status
            self._last_change_s = now_s
        self._held_state = state
        return state


def _max_status(a: str, b: str) -> str:
    return a if STATUS_ORDER.get(a, 0) >= STATUS_ORDER.get(b, 0) else b


def _action_for(status: str) -> str:
    return {
        "SAFE": "ROUTE CLEAR",
        "WARNING": "SLOW DOWN / CHECK SIDE",
        "DANGER": "BRAKE / AVOID",
        "UNKNOWN": "SENSOR CHECK",
    }.get(status, "SENSOR CHECK")


def _ttc_summary(ttc: TTCState | None) -> str:
    if ttc is None or ttc.ttc_sec is None:
        return "none"
    return f"{ttc.sector} {ttc.ttc_sec:.1f}s +{ttc.speed_mm_s:.0f}mm/s"


def _lidar_summary(lidar: LidarDistances) -> str:
    nearest = "n/a" if lidar.nearest_mm is None else f"{int(round(lidar.nearest_mm))}mm"
    sector_dist = "n/a" if lidar.sector_distance_mm is None else f"{int(round(lidar.sector_distance_mm))}mm"
    return f"nearest={nearest} sector={lidar.active_sector} distance={sector_dist}"

