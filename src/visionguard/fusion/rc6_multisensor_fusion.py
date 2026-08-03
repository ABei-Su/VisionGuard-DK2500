from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .g60_context import G60ContextResult
from .h30_pose_risk import H30PoseRiskResult, base_status_to_score


@dataclass
class RC6FusionResult:
    base_risk_status: str
    base_risk_score: float
    h30_pose_status: str
    h30_pose_score: float
    g60_context_status: str
    g60_context_score: float
    final_risk_status: str
    final_risk_score: float
    risk_sources: list[str] = field(default_factory=list)
    h30_fusion_enabled: bool = False
    g60_fusion_enabled: bool = False
    alerts_enabled: bool = False
    h30_yaw_display_only: bool = True
    g60_course_display_only: bool = True
    g60_no_fix_no_risk: bool = True


def fuse_rc6(
    *,
    base_risk_status: str,
    base_risk_score: float | None = None,
    h30_pose_result: H30PoseRiskResult | None = None,
    g60_context_result: G60ContextResult | None = None,
    enable_h30_fusion: bool = False,
    enable_g60_context: bool = False,
    enable_g60_fusion: bool = False,
    enable_alerts: bool = False,
) -> RC6FusionResult:
    base_score = base_status_to_score(base_risk_status) if base_risk_score is None else float(base_risk_score)
    final_score = base_score
    sources = [f"BASE_{str(base_risk_status or 'UNKNOWN').upper()}"]
    h30_status = "OFF"
    h30_score = 0.0
    if enable_h30_fusion and h30_pose_result is not None and h30_pose_result.h30_valid:
        h30_status = h30_pose_result.h30_pose_status
        h30_score = h30_pose_result.h30_pose_score
        if h30_score > final_score:
            final_score = h30_score
        sources.extend(h30_pose_result.risk_sources)
    elif h30_pose_result is not None:
        h30_status = h30_pose_result.h30_pose_status
        h30_score = h30_pose_result.h30_pose_score

    g60_status = "OFF"
    g60_score = 0.0
    if g60_context_result is not None:
        g60_status = g60_context_result.g60_context_status
        g60_score = g60_context_result.g60_context_score
    if enable_g60_context and enable_g60_fusion and g60_context_result is not None and g60_context_result.g60_fix_valid and g60_context_result.fusion_allowed:
        bucket = g60_context_result.speed_bucket
        if final_score >= 0.35 and bucket == "MOVING":
            final_score = max(final_score, min(1.0, final_score + 0.05))
            sources.append("G60_SPEED_CONTEXT")
        elif final_score >= 0.35 and bucket == "FAST":
            final_score = max(final_score, min(1.0, final_score + 0.10))
            sources.append("G60_FAST_CONTEXT")
        elif h30_score >= 0.35 and bucket == "FAST":
            final_score = max(final_score, min(1.0, h30_score + 0.10))
            sources.append("G60_FAST_WITH_H30_POSE")

    if final_score >= 0.75:
        final_status = "DANGER"
    elif final_score >= 0.35:
        final_status = "WARNING"
    else:
        final_status = "OK"
    return RC6FusionResult(
        base_risk_status=base_risk_status,
        base_risk_score=base_score,
        h30_pose_status=h30_status,
        h30_pose_score=h30_score,
        g60_context_status=g60_status,
        g60_context_score=g60_score,
        final_risk_status=final_status,
        final_risk_score=final_score,
        risk_sources=sources,
        h30_fusion_enabled=bool(enable_h30_fusion),
        g60_fusion_enabled=bool(enable_g60_fusion),
        alerts_enabled=bool(enable_alerts),
        h30_yaw_display_only=True,
        g60_course_display_only=True,
        g60_no_fix_no_risk=True,
    )
