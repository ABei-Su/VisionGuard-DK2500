from __future__ import annotations

from dataclasses import dataclass

from visionguard.fusion.risk_fusion_final import FinalRiskState, RiskFusionFinal


@dataclass
class V4RiskState:
    base: FinalRiskState
    model_stage: str
    pseudo_label_enabled: bool
    npu_acceleration: str

    @property
    def status(self) -> str:
        return self.base.status

    @property
    def score(self) -> int:
        return self.base.score

    @property
    def reason(self) -> str:
        return self.base.reason

    @property
    def action(self) -> str:
        return self.base.action


class RiskFusionV4(RiskFusionFinal):
    """Thin V4 wrapper over the Final V3 fusion with model-stage metadata."""

