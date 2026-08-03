from __future__ import annotations

from dataclasses import dataclass, field

from visionguard.fusion.risk_fusion_v2 import LidarDistances, RiskFusionV2
from visionguard.fusion.ttc_estimator import TTCState
from visionguard.perception.detection_types import FilteredDetections, TrackedDetection


@dataclass
class FinalRiskState:
    status: str = "UNKNOWN"
    score: int = 20
    action: str = "SENSOR CHECK"
    reason: str = "sensor waiting"
    active_sector: str = "UNKNOWN"
    object_summary: str = "none"
    lidar_summary: str = "LiDAR waiting"
    ttc_summary: str = "none"
    perception_layer: str = "YOLO baseline idle"
    tracking_layer: str = "tracks waiting"
    lidar_layer: str = "LiDAR waiting"
    ttc_layer: str = "TTC waiting"
    decision_layer: str = "waiting"
    debug: dict[str, object] = field(default_factory=dict)


class RiskFusionFinal:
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
        self._fusion = RiskFusionV2(
            high_risk_classes=high_risk_classes,
            medium_risk_classes=medium_risk_classes,
            warn_mm=warn_mm,
            danger_mm=danger_mm,
            critical_mm=critical_mm,
            ttc_warning_sec=ttc_warning_sec,
            ttc_danger_sec=ttc_danger_sec,
            sector_filter=sector_filter,
        )

    def update(
        self,
        *,
        lidar: LidarDistances,
        ttc_by_sector: dict[str, TTCState],
        stable_tracks: dict[str, list[TrackedDetection]],
        all_tracks: dict[str, list[TrackedDetection]],
        filter_results: dict[str, FilteredDetections],
        now_s: float,
    ) -> FinalRiskState:
        base = self._fusion.update(
            lidar=lidar,
            ttc_by_sector=ttc_by_sector,
            stable_tracks=stable_tracks,
            filter_results=filter_results,
            now_s=now_s,
        )
        high_count = sum(result.high_risk_count for result in filter_results.values())
        medium_count = sum(result.medium_risk_count for result in filter_results.values())
        blocked_count = sum(result.blocked_total for result in filter_results.values())
        stable_count = sum(len(values) for values in stable_tracks.values())
        track_count = sum(len(values) for values in all_tracks.values())
        ttc_text = base.ttc_summary
        return FinalRiskState(
            status=base.status,
            score=base.risk_score,
            action=base.action,
            reason=base.reason,
            active_sector=base.active_sector,
            object_summary=base.object_summary,
            lidar_summary=base.lidar_summary,
            ttc_summary=ttc_text,
            perception_layer=f"accepted high={high_count} medium={medium_count} filtered={blocked_count}",
            tracking_layer=f"stable_tracks={stable_count} total_tracks={track_count}",
            lidar_layer=base.lidar_summary,
            ttc_layer=f"TTC {ttc_text}",
            decision_layer=f"{base.status}: {base.reason}",
            debug=dict(base.debug),
        )

