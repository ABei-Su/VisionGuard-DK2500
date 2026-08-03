from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class H30PoseRiskResult:
    h30_valid: bool
    h30_pose_status: str
    h30_pose_score: float
    h30_pose_reason: str
    pitch_abs: float | None
    roll_abs: float | None
    yaw_display_only: bool
    fusion_allowed: bool
    alert_allowed: bool
    risk_sources: list[str] = field(default_factory=list)


class H30PoseRiskEvaluator:
    """Display/shadow/fusion helper for H30 pitch/roll pose risk.

    Yaw is intentionally display-only. This class never talks to hardware and
    never triggers alerts by itself.
    """

    def __init__(self, warn_deg: float = 25.0, danger_deg: float = 45.0, debounce_seconds: float = 0.5) -> None:
        self.warn_deg = float(warn_deg)
        self.danger_deg = float(danger_deg)
        self.debounce_seconds = max(0.0, float(debounce_seconds))
        self._candidate_status = "OK"
        self._candidate_since: float | None = None
        self._stable_status = "OK"

    def evaluate(
        self,
        *,
        pitch_deg: float | None,
        roll_deg: float | None,
        yaw_deg: float | None,
        valid: bool,
        accel_norm: float | None,
        quat_norm: float | None,
        timestamp_s: float,
        fusion_allowed: bool = False,
        alert_allowed: bool = False,
    ) -> H30PoseRiskResult:
        if not valid or pitch_deg is None or roll_deg is None:
            self._candidate_status = "INVALID"
            self._candidate_since = timestamp_s
            self._stable_status = "INVALID"
            return H30PoseRiskResult(
                h30_valid=False,
                h30_pose_status="INVALID",
                h30_pose_score=0.0,
                h30_pose_reason="H30_INVALID_OR_UNAVAILABLE",
                pitch_abs=None if pitch_deg is None else abs(float(pitch_deg)),
                roll_abs=None if roll_deg is None else abs(float(roll_deg)),
                yaw_display_only=True,
                fusion_allowed=bool(fusion_allowed),
                alert_allowed=bool(alert_allowed),
            )

        pitch_abs = abs(float(pitch_deg))
        roll_abs = abs(float(roll_deg))
        max_abs = max(pitch_abs, roll_abs)
        target_status = "OK"
        target_score = 0.0
        source = ""
        if max_abs >= self.danger_deg:
            target_status = "DANGER"
            target_score = 0.65
            source = "H30_POSE_DANGER"
        elif max_abs >= self.warn_deg:
            target_status = "WARN"
            target_score = 0.35
            source = "H30_POSE_WARN"

        if target_status != self._candidate_status:
            self._candidate_status = target_status
            self._candidate_since = timestamp_s

        elapsed = timestamp_s - self._candidate_since if self._candidate_since is not None else 0.0
        current_rank = _rank(self._stable_status)
        target_rank = _rank(target_status)
        if target_rank > current_rank:
            if elapsed >= self.debounce_seconds:
                self._stable_status = target_status
        else:
            # Downgrade a little faster, but still avoid one-frame chatter.
            if elapsed >= min(self.debounce_seconds, 0.25):
                self._stable_status = target_status

        stable_status = self._stable_status
        score = {"OK": 0.0, "WARN": 0.35, "DANGER": 0.65, "INVALID": 0.0}.get(stable_status, 0.0)
        reasons: list[str] = []
        if stable_status == "OK":
            reasons.append("H30_POSE_OK")
        elif stable_status == "WARN":
            reasons.append("H30_PITCH_ROLL_WARN")
        elif stable_status == "DANGER":
            reasons.append("H30_PITCH_ROLL_DANGER")
        if stable_status != target_status:
            reasons.append(f"DEBOUNCE_PENDING_{target_status}")
        if quat_norm is not None and not (0.95 <= float(quat_norm) <= 1.05):
            reasons.append("QUAT_NORM_ANOMALY")
        if accel_norm is not None and not (5.0 <= float(accel_norm) <= 14.0):
            reasons.append("ACCEL_NORM_ANOMALY")

        sources = []
        if source and stable_status == target_status:
            sources.append(source)
        return H30PoseRiskResult(
            h30_valid=True,
            h30_pose_status=stable_status,
            h30_pose_score=score,
            h30_pose_reason=";".join(reasons),
            pitch_abs=pitch_abs,
            roll_abs=roll_abs,
            yaw_display_only=True,
            fusion_allowed=bool(fusion_allowed),
            alert_allowed=bool(alert_allowed),
            risk_sources=sources,
        )


def fuse_h30_with_base_status(base_status: str, h30_result: H30PoseRiskResult | None, enable_h30_fusion: bool) -> tuple[str, float, list[str]]:
    base_score = base_status_to_score(base_status)
    sources = [f"BASE_{str(base_status or 'UNKNOWN').upper()}"]
    if enable_h30_fusion and h30_result is not None and h30_result.h30_valid and h30_result.fusion_allowed:
        score = max(base_score, h30_result.h30_pose_score)
        sources.extend(h30_result.risk_sources)
    else:
        score = base_score
    if score >= 0.75:
        return "DANGER", score, sources
    if score >= 0.35:
        return "WARNING", score, sources
    return "OK", score, sources


def base_status_to_score(status: str) -> float:
    value = str(status or "UNKNOWN").upper()
    if value in {"DANGER", "ALERT"}:
        return 1.0
    if value in {"WARNING", "WARN"}:
        return 0.5
    return 0.0


def _rank(status: str) -> int:
    return {"INVALID": -1, "OK": 0, "WARN": 1, "DANGER": 2}.get(str(status).upper(), 0)
