"""Sensor fusion and risk assessment."""

from visionguard.fusion.risk_fusion import RiskFusion
from visionguard.fusion.ttc import compute_ttc, estimate_relative_speed

__all__ = ["RiskFusion", "compute_ttc", "estimate_relative_speed"]
