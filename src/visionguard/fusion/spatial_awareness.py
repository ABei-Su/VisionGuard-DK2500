from __future__ import annotations

from typing import Any
import time

from visionguard.fusion.types import SpatialAwarenessState
from visionguard.lidar.mock_lidar import summarize_scan, zone_for_angle
from visionguard.lidar.types import LidarScan, LidarSectorSummary

RISK_ORDER = {"SAFE": 0, "NOTICE": 1, "WARNING": 2, "DANGER": 3}
SCORE_BANDS = {"SAFE": (0, 24), "NOTICE": (25, 49), "WARNING": (50, 74), "DANGER": (75, 100)}
RELEVANT_CLASSES = {"person", "bicycle", "car", "motorcycle", "bus", "truck"}
_FRONT_ZONES = {"front", "front_left", "front_right"}
_REAR_ZONES = {"rear", "rear_left", "rear_right"}
_SIDE_ZONES = {"left", "right", "rear_left", "rear_right"}
_LAST_STABLE_LEVEL = "SAFE"
_LAST_STABLE_TS = 0.0


def reset_spatial_awareness_history() -> None:
    global _LAST_STABLE_LEVEL, _LAST_STABLE_TS
    _LAST_STABLE_LEVEL = "SAFE"
    _LAST_STABLE_TS = 0.0


def compute_spatial_awareness(
    yolo_detections: list[Any] | None,
    lidar_scan_or_summary: LidarScan | LidarSectorSummary | None,
    imu_state: Any | None,
    tof_state: Any | None = None,
    radar_state: Any | None = None,
    voice_state: Any | None = None,
    config: dict[str, Any] | None = None,
) -> SpatialAwarenessState:
    cfg = config or {}
    danger = float(cfg.get("danger_distance_m", cfg.get("danger_distance", 1.0)))
    warning = float(cfg.get("warning_distance_m", cfg.get("warning_distance", 2.0)))
    notice = float(cfg.get("notice_distance_m", cfg.get("notice_distance", 3.5)))
    downgrade_hold_s = float(cfg.get("downgrade_hold_s", cfg.get("risk_downgrade_hold_s", 0.8)))
    hysteresis_enabled = bool(cfg.get("hysteresis_enabled", True))
    summary = _to_summary(lidar_scan_or_summary, cfg)
    now = time.time()
    if isinstance(lidar_scan_or_summary, LidarScan):
        now = lidar_scan_or_summary.timestamp

    state = SpatialAwarenessState(timestamp=now)
    state.front_clearance_m = _min_valid(_value(summary, "front"), _value(summary, "front_left"), _value(summary, "front_right"))
    state.left_clearance_m = _min_valid(_value(summary, "left"), _value(summary, "front_left"), _value(summary, "rear_left"))
    state.right_clearance_m = _min_valid(_value(summary, "right"), _value(summary, "front_right"), _value(summary, "rear_right"))
    state.rear_clearance_m = _min_valid(_value(summary, "rear"), _value(summary, "rear_left"), _value(summary, "rear_right"))
    state.nearest_obstacle_distance_m = None if summary is None else summary.nearest_distance_m
    state.nearest_obstacle_angle_deg = None if summary is None else summary.nearest_angle_deg
    state.nearest_zone = None if summary is None else summary.nearest_zone or zone_for_angle(summary.nearest_angle_deg)
    state.nearest_obstacle_zone = state.nearest_zone

    _fill_imu_state(state, imu_state)
    yolo = yolo_detections or []
    state.yolo_objects = [str(getattr(det, "class_name", "unknown")) for det in yolo]
    state.yolo_primary_class = state.yolo_objects[0] if state.yolo_objects else None
    state.voice_command = None if voice_state is None else getattr(voice_state, "command", None)

    contributions: list[tuple[float, str, str | None, str | None]] = []

    nearest = state.nearest_obstacle_distance_m
    if nearest is not None:
        zone = state.nearest_zone or "unknown"
        if nearest <= danger:
            contributions.append((85, f"LiDAR nearest {nearest:.2f}m in {zone} <= danger {danger:.2f}m", zone, "lidar"))
        elif nearest <= warning:
            score = 68 if zone in _FRONT_ZONES else 60
            contributions.append((score, f"LiDAR nearest {nearest:.2f}m in {zone} <= warning {warning:.2f}m", zone, "lidar"))
        elif nearest <= notice:
            contributions.append((38, f"LiDAR nearest {nearest:.2f}m in {zone} <= notice {notice:.2f}m", zone, "lidar"))

    _distance_zone_contribution(contributions, "front", state.front_clearance_m, danger, warning, notice, front_weight=True)
    _distance_zone_contribution(contributions, "rear_left", _value(summary, "rear_left"), danger, warning, notice)
    _distance_zone_contribution(contributions, "rear_right", _value(summary, "rear_right"), danger, warning, notice)
    _distance_zone_contribution(contributions, "rear", _value(summary, "rear"), danger, warning, notice)
    _distance_zone_contribution(contributions, "left", _value(summary, "left"), danger, warning, notice, side_only=True)
    _distance_zone_contribution(contributions, "right", _value(summary, "right"), danger, warning, notice, side_only=True)

    relevant = [name for name in state.yolo_objects if name in RELEVANT_CLASSES]
    if relevant:
        if state.front_clearance_m is not None and state.front_clearance_m <= warning:
            score = 74 if state.front_clearance_m > danger else 88
            contributions.append((score, f"YOLO detected {relevant[0]} + front clearance {state.front_clearance_m:.2f}m", "front", f"yolo_{relevant[0]}"))
        else:
            contributions.append((32, f"YOLO detected {relevant[0]} while LiDAR front is not close", "front", f"yolo_{relevant[0]}"))

    legacy_tof_enabled = _legacy_source_enabled(cfg, "tof")
    legacy_radar_enabled = _legacy_source_enabled(cfg, "radar")
    if legacy_radar_enabled and radar_state is not None and getattr(radar_state, "moving_target", False):
        dist = getattr(radar_state, "moving_distance_m", None)
        if dist is not None and dist <= warning:
            contributions.append((58, f"legacy radar moving target {dist:.2f}m <= warning {warning:.2f}m", "rear", "legacy_radar"))

    if legacy_tof_enabled and tof_state is not None:
        tof_dist = getattr(tof_state, "distance_m", None)
        if tof_dist is not None and tof_dist <= danger:
            contributions.append((82, f"legacy TOF distance {tof_dist:.2f}m <= danger {danger:.2f}m", "front", "legacy_tof"))
        elif tof_dist is not None and tof_dist <= warning:
            contributions.append((62, f"legacy TOF distance {tof_dist:.2f}m <= warning {warning:.2f}m", "front", "legacy_tof"))

    if state.head_turning_direction == "left" and _min_valid(state.left_clearance_m, _value(summary, "rear_left")) is not None:
        side_dist = _min_valid(state.left_clearance_m, _value(summary, "rear_left"))
        if side_dist is not None and side_dist <= warning:
            contributions.append((64, f"head turning left + left/rear_left obstacle {side_dist:.2f}m <= warning {warning:.2f}m", "left", "imu_head_turn"))
    if state.head_turning_direction == "right" and _min_valid(state.right_clearance_m, _value(summary, "rear_right")) is not None:
        side_dist = _min_valid(state.right_clearance_m, _value(summary, "rear_right"))
        if side_dist is not None and side_dist <= warning:
            contributions.append((64, f"head turning right + right/rear_right obstacle {side_dist:.2f}m <= warning {warning:.2f}m", "right", "imu_head_turn"))
    if state.imu_pitch is not None and abs(state.imu_pitch) >= 25:
        contributions.append((35, f"IMU pitch {state.imu_pitch:.1f}deg unusually high", None, "imu_posture"))
    if state.imu_roll is not None and abs(state.imu_roll) >= 35:
        contributions.append((55, f"IMU roll {state.imu_roll:.1f}deg may indicate instability", None, "imu_posture"))

    if state.voice_command in {"stop", "emergency", "emergency_stop"}:
        state.emergency = True
        contributions.append((100, f"voice command {state.voice_command}", None, "voice"))
    elif state.voice_command == "quiet":
        contributions.append((25, "voice command quiet: suppress buzzer only", None, "voice"))
    elif state.voice_command == "demo":
        contributions.append((25, "voice command demo", None, "voice"))
    elif state.voice_command in {"rear", "rear_view", "left", "right"}:
        contributions.append((30, f"voice command {state.voice_command}", None, "voice"))

    if contributions:
        primary = max(contributions, key=lambda item: item[0])
        state.risk_score = max(0.0, min(100.0, primary[0]))
        state.primary_threat_zone = primary[2]
        state.primary_threat_type = primary[3]
        state.reasons = [reason for _, reason, _, _ in sorted(contributions, key=lambda item: item[0], reverse=True)[:6]]
    else:
        state.risk_score = 0.0
        state.reasons = ["clear spatial awareness"]

    state.raw_risk_level = _risk_from_score(state.risk_score)
    state.stable_risk_level = _apply_hysteresis(state.raw_risk_level, now, downgrade_hold_s, hysteresis_enabled)
    if RISK_ORDER[state.stable_risk_level] > RISK_ORDER[state.raw_risk_level]:
        held_floor = {"NOTICE": 25.0, "WARNING": 50.0, "DANGER": 75.0}.get(state.stable_risk_level, 0.0)
        state.risk_score = max(state.risk_score, held_floor)
        state.reasons.insert(0, f"risk held by hysteresis: {state.raw_risk_level} -> {state.stable_risk_level}")
    state.risk_level = state.stable_risk_level
    state.riding_mode = "rear aware" if (state.primary_threat_zone or state.nearest_zone) in _REAR_ZONES and state.risk_level in {"WARNING", "DANGER"} else "cruise"
    state.recommended_action = _recommended_action(state)
    state.alert_pattern = _alert_pattern_for(state)
    return state


def _legacy_source_enabled(cfg: dict[str, Any], source: str) -> bool:
    legacy_cfg = cfg.get("legacy_fusion", {})
    if not isinstance(legacy_cfg, dict):
        legacy_cfg = {}
    enabled = bool(legacy_cfg.get("enabled", cfg.get("legacy_fusion_enabled", False)))
    if not enabled:
        return False
    allow_mock_risk = bool(legacy_cfg.get("allow_mock_risk", cfg.get("allow_mock_risk", False)))
    source_cfg = cfg.get(source, {})
    if isinstance(source_cfg, dict):
        source_mode = str(source_cfg.get("mode", cfg.get(f"{source}_mode", "unknown"))).lower()
    else:
        source_mode = "unknown"
    if source_mode == "mock" and not allow_mock_risk:
        return False
    return True

def _to_summary(value: LidarScan | LidarSectorSummary | None, cfg: dict[str, Any]) -> LidarSectorSummary | None:
    if value is None:
        return None
    if isinstance(value, LidarSectorSummary):
        return value
    if isinstance(value, LidarScan):
        return summarize_scan(
            value,
            max_distance_m=float(cfg.get("max_distance_m", 12.0)),
            min_quality=cfg.get("min_quality"),
        )
    return None


def _fill_imu_state(state: SpatialAwarenessState, imu_state: Any | None) -> None:
    if imu_state is None:
        return
    state.imu_yaw = _get_float(imu_state, "yaw", "yaw_deg")
    state.imu_pitch = _get_float(imu_state, "pitch", "pitch_deg")
    state.imu_roll = _get_float(imu_state, "roll", "roll_deg")
    if state.imu_yaw is not None:
        if state.imu_yaw > 25.0:
            state.head_turning_direction = "left"
        elif state.imu_yaw < -25.0:
            state.head_turning_direction = "right"
        else:
            state.head_turning_direction = "center"


def _distance_zone_contribution(
    contributions: list[tuple[float, str, str | None, str | None]],
    zone: str,
    distance: float | None,
    danger: float,
    warning: float,
    notice: float,
    *,
    front_weight: bool = False,
    side_only: bool = False,
) -> None:
    if distance is None:
        return
    if distance <= danger:
        score = 90 if front_weight else 78 if zone == "rear" else 72
        level_name = "danger"
        threshold = danger
    elif distance <= warning:
        score = 70 if front_weight else 58 if zone in {"rear_left", "rear_right"} else 54
        level_name = "warning"
        threshold = warning
    elif distance <= notice and not side_only:
        score = 36
        level_name = "notice"
        threshold = notice
    else:
        return
    contributions.append((score, f"LiDAR {zone} {distance:.2f}m <= {level_name} {threshold:.2f}m", zone, "lidar"))


def _value(summary: LidarSectorSummary | None, zone: str) -> float | None:
    if summary is None:
        return None
    return summary.clearance_for_zone(zone)


def _risk_from_score(score: float) -> str:
    if score >= 75:
        return "DANGER"
    if score >= 50:
        return "WARNING"
    if score >= 25:
        return "NOTICE"
    return "SAFE"


def _apply_hysteresis(raw: str, now: float, hold_s: float, enabled: bool) -> str:
    global _LAST_STABLE_LEVEL, _LAST_STABLE_TS
    if not enabled:
        _LAST_STABLE_LEVEL = raw
        _LAST_STABLE_TS = now
        return raw
    if RISK_ORDER[raw] >= RISK_ORDER[_LAST_STABLE_LEVEL]:
        _LAST_STABLE_LEVEL = raw
        _LAST_STABLE_TS = now
        return raw
    if now - _LAST_STABLE_TS >= hold_s:
        _LAST_STABLE_LEVEL = raw
        _LAST_STABLE_TS = now
    return _LAST_STABLE_LEVEL


def _recommended_action(state: SpatialAwarenessState) -> str:
    if state.emergency or state.risk_level == "DANGER" and state.primary_threat_zone in {"front", "front_left", "front_right", None}:
        return "STOP" if state.emergency else "BRAKE"
    if state.risk_level == "DANGER":
        return "CHECK_REAR" if state.primary_threat_zone in _REAR_ZONES else "BRAKE"
    if state.risk_level == "WARNING":
        if state.primary_threat_zone == "rear_left":
            return "LOOK_LEFT"
        if state.primary_threat_zone == "rear_right":
            return "LOOK_RIGHT"
        if state.primary_threat_zone in {"rear"}:
            return "CHECK_REAR"
        if state.primary_threat_zone in {"left"}:
            return "LOOK_LEFT"
        if state.primary_threat_zone in {"right"}:
            return "LOOK_RIGHT"
        return "SLOW_DOWN"
    if state.risk_level == "NOTICE":
        return "CHECK_REAR" if state.primary_threat_zone in _REAR_ZONES else "KEEP"
    return "KEEP"


def _alert_pattern_for(state: SpatialAwarenessState) -> str:
    zone = state.primary_threat_zone or state.nearest_zone or ""
    if state.risk_level == "DANGER":
        if zone.startswith("front"):
            return "front"
        if zone == "rear_left":
            return "rear_left"
        if zone == "rear_right":
            return "rear_right"
        if zone == "rear":
            return "rear"
        return "danger"
    if state.risk_level == "WARNING":
        if zone == "rear_left":
            return "rear_left"
        if zone == "rear_right":
            return "rear_right"
        if zone.startswith("front"):
            return "front"
        return "warning"
    if state.risk_level == "NOTICE":
        return "notice"
    return "off"


def _min_valid(*values: float | None) -> float | None:
    valid = [v for v in values if v is not None]
    return min(valid) if valid else None


def _get_float(obj: Any, *names: str) -> float | None:
    for name in names:
        value = getattr(obj, name, None)
        if value is not None:
            try:
                return float(value)
            except (TypeError, ValueError):
                return None
    return None
