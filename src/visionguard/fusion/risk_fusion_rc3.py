from __future__ import annotations

from dataclasses import dataclass

from .imu_lidar_alignment import ImuLidarAlignmentState


@dataclass
class Rc3RiskExplanation:
    base_reason: str
    imu_reason: str = ""
    combined_reason: str = ""


def augment_reason_with_imu(base_reason: str, alignment: ImuLidarAlignmentState | None) -> Rc3RiskExplanation:
    if alignment is None or alignment.motion_state == "UNKNOWN":
        return Rc3RiskExplanation(base_reason, "IMU LOST", base_reason)
    notes: list[str] = []
    if alignment.motion_state == "TURNING_LEFT":
        notes.append("rider turning left")
    elif alignment.motion_state == "TURNING_RIGHT":
        notes.append("rider turning right")
    if alignment.helmet_tilt not in {"", "NONE"}:
        notes.append("helmet tilt detected")
    imu_reason = "; ".join(notes)
    combined = base_reason if not imu_reason else f"{base_reason} | {imu_reason}"
    return Rc3RiskExplanation(base_reason, imu_reason, combined)
