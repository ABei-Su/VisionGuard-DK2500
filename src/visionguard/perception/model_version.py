from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelVersion:
    stage: str = "baseline"
    teacher_model: str = "models/yolov8n_openvino_model/yolov8n.xml"
    student_model: str = ""

    @property
    def display_name(self) -> str:
        if self.stage == "custom" and self.student_model:
            return "CUSTOM MODEL"
        if self.stage == "pseudo":
            return "PSEUDO DATASET READY"
        return "COCO BASELINE TEACHER"

    @property
    def custom_trained(self) -> bool:
        return self.stage == "custom" and bool(self.student_model)

