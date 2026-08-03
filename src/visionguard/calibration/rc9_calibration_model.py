from __future__ import annotations

from dataclasses import dataclass, field
from time import time


@dataclass
class H30Calibration:
    pitch_offset_deg: float = 0.0
    roll_offset_deg: float = 0.0
    yaw_reference_deg: float = 0.0
    sample_name: str = "normal_mount"
    samples: int = 0
    note: str = "Display-only H30 offsets. Yaw reference is not fusion input."


@dataclass
class LidarCalibration:
    lidar_yaw_offset_deg: float = 0.0
    note: str = "Display-only radar rotation. Raw LiDAR parsing and risk thresholds are unchanged."


@dataclass
class CameraMountCheck:
    front_main: str = "/dev/video0"
    rear_left: str = "/dev/video2"
    rear_right: str = "/dev/video4"
    labels_confirmed: bool = False
    note: str = "Label check only. Camera mapping is not modified."


@dataclass
class RC9Calibration:
    version: str = "rc9"
    created_at_s: float = field(default_factory=time)
    h30: H30Calibration = field(default_factory=H30Calibration)
    lidar: LidarCalibration = field(default_factory=LidarCalibration)
    cameras: CameraMountCheck = field(default_factory=CameraMountCheck)
    display_only: bool = True
    fusion_modified: bool = False
    raw_sensor_modified: bool = False
