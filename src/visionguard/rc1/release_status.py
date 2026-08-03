from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass
class RC1ReleaseStatus:
    release: str = "Software Final RC1"
    hardware: str = "3CAM + T-mini Plus LiDAR"
    openvino_npu: str = "READY"
    model_stage: str = "COCO BASELINE TEACHER"
    custom_model_trained: bool = False
    pseudo_pipeline_ready: bool = True
    ground_truth_available: bool = False
    nncf_int8_complete: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def default_status() -> RC1ReleaseStatus:
    return RC1ReleaseStatus()

