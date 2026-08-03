from __future__ import annotations

from typing import Any
import logging
import time

from visionguard.fusion.ttc import compute_ttc, estimate_relative_speed
from visionguard.types import Detection, ImuData, RadarData, SystemState, TofData, VoiceCommand


LOGGER = logging.getLogger(__name__)
RISK_ORDER = {"SAFE": 0, "NOTICE": 1, "WARNING": 2, "DANGER": 3}


class RiskFusion:
    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.ttc_warning_s = float(config.get("ttc_warning_s", 3.0))
        self.ttc_danger_s = float(config.get("ttc_danger_s", 1.5))
        self.smoothing_alpha = float(config.get("smoothing_alpha", 0.35))
        self.warning_distance_m = float(config.get("warning_distance_m", 2.0))
        self.danger_distance_m = float(config.get("danger_distance_m", 1.0))
        self.yolo_near_distance_m = float(config.get("yolo_near_distance_m", 4.0))
        self._prev_distance: float | None = None
        self._prev_time: float | None = None
        self._smoothed_speed: float | None = None

    def update(
        self,
        tof: TofData | None,
        radar: RadarData | None,
        detections: list[Detection] | None,
        imu: ImuData | None,
        voice: VoiceCommand | None = None,
        fps: float = 0.0,
    ) -> SystemState:
        now = time.time()
        detections = detections or []
        ttc_s = self._update_ttc(tof)
        level = "SAFE"
        reasons: list[str] = []

        if tof and tof.valid and tof.distance_m is not None:
            if tof.distance_m <= self.danger_distance_m:
                level, reasons = _raise(level, "DANGER", reasons, f"TOF distance {tof.distance_m:.2f}m <= danger {self.danger_distance_m:.2f}m")
            elif tof.distance_m <= self.warning_distance_m:
                level, reasons = _raise(level, "WARNING", reasons, f"TOF distance {tof.distance_m:.2f}m <= warning {self.warning_distance_m:.2f}m")
            else:
                reasons.append(f"TOF clear {tof.distance_m:.2f}m")

        if ttc_s is not None:
            if ttc_s <= self.ttc_danger_s:
                level, reasons = _raise(level, "DANGER", reasons, f"TTC {ttc_s:.2f}s <= danger {self.ttc_danger_s:.2f}s")
            elif ttc_s <= self.ttc_warning_s:
                level, reasons = _raise(level, "WARNING", reasons, f"TTC {ttc_s:.2f}s <= warning {self.ttc_warning_s:.2f}s")

        if radar and radar.human_present:
            if radar.moving_target and _distance_close(radar.moving_distance_m, self.warning_distance_m + 1.0):
                level, reasons = _raise(level, "WARNING", reasons, "Radar moving target approaching")
            elif radar.stationary_target:
                level, reasons = _raise(level, "NOTICE", reasons, "Radar stationary target present")

        for detection in detections:
            if detection.class_name in {"car", "person", "motorcycle", "bicycle"}:
                if detection.distance_m is not None and detection.distance_m <= self.yolo_near_distance_m:
                    level, reasons = _raise(level, "WARNING", reasons, f"YOLO near {detection.class_name} at {detection.distance_m:.1f}m")
                else:
                    level, reasons = _raise(level, "NOTICE", reasons, f"YOLO detected {detection.class_name}")

        reason = "; ".join(reasons) if reasons else "No active hazards"
        return SystemState(
            timestamp=now,
            imu=imu,
            tof=tof,
            radar=radar,
            voice=voice,
            detections=detections,
            risk_level=level,
            risk_reason=reason,
            ttc_s=ttc_s,
            fps=fps,
        )

    def _update_ttc(self, tof: TofData | None) -> float | None:
        if not tof or not tof.valid or tof.distance_m is None:
            return None
        dt = None if self._prev_time is None else tof.timestamp - self._prev_time
        raw_speed = estimate_relative_speed(self._prev_distance, tof.distance_m, dt)
        self._prev_distance = tof.distance_m
        self._prev_time = tof.timestamp
        if raw_speed is None:
            return None
        if self._smoothed_speed is None:
            self._smoothed_speed = raw_speed
        else:
            alpha = max(0.0, min(1.0, self.smoothing_alpha))
            self._smoothed_speed = alpha * raw_speed + (1.0 - alpha) * self._smoothed_speed
        return compute_ttc(tof.distance_m, self._smoothed_speed)


def _raise(current: str, candidate: str, reasons: list[str], reason: str) -> tuple[str, list[str]]:
    if RISK_ORDER[candidate] > RISK_ORDER[current]:
        current = candidate
    reasons.append(reason)
    return current, reasons


def _distance_close(distance_m: float | None, threshold: float) -> bool:
    return distance_m is None or distance_m <= threshold
