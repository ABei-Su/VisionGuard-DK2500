from __future__ import annotations

from dataclasses import dataclass
import math
import time
from typing import Callable

import numpy as np

from visionguard.imu.bno080 import euler_deg_to_quaternion
from visionguard.lidar.mock_lidar import generate_mock_scan, summarize_scan
from visionguard.lidar.types import LidarScan, LidarSectorSummary
from visionguard.types import CameraFrame, Detection, ImuData, RadarData, TofData, VoiceCommand


SCENARIO_NAMES = (
    "safe_cruise",
    "pedestrian_close",
    "rear_vehicle_approaching",
    "blind_spot_bicycle",
    "sudden_obstacle",
    "voice_command_stop",
    "sensor_disagreement",
    "front_person_close",
    "rear_left_vehicle_approaching",
    "rear_right_bicycle_approaching",
    "sudden_front_obstacle",
    "head_turn_left_blindspot",
    "noisy_lidar",
)

CLASS_IDS = {
    "person": 0,
    "bicycle": 1,
    "car": 2,
    "motorcycle": 3,
    "bus": 5,
    "truck": 7,
    "traffic light": 9,
    "stop sign": 11,
}


@dataclass
class ScenarioSample:
    timestamp: float
    scenario: str
    phase: str
    imu: ImuData
    tof: TofData
    radar: RadarData
    voice: VoiceCommand
    detections: list[Detection]
    front_main: CameraFrame
    rear_left: CameraFrame
    rear_right: CameraFrame
    note: str
    lidar_scan: LidarScan | None = None
    lidar_summary: LidarSectorSummary | None = None


class SimulationScenario:
    """Reusable no-hardware scenario that emits the same data types as real modules."""

    def __init__(self, name: str, start_time: float | None = None, seed: int | None = None) -> None:
        if name not in SCENARIO_NAMES:
            raise KeyError(f"Unknown scenario: {name}")
        self.name = name
        self.start_time = time.time() if start_time is None else start_time
        self.seed = seed

    def sample(self, elapsed_s: float, frame_width: int = 640, frame_height: int = 480) -> ScenarioSample:
        now = self.start_time + elapsed_s
        sample = _SCENARIOS[self.name](now, elapsed_s, frame_width, frame_height)
        if sample.lidar_scan is not None:
            sample.lidar_scan = generate_mock_scan(_lidar_scenario_for(sample.scenario), timestamp=now, elapsed_s=elapsed_s, seed=self.seed)
            sample.lidar_summary = summarize_scan(sample.lidar_scan)
        return sample


def available_scenarios() -> tuple[str, ...]:
    return SCENARIO_NAMES


def get_scenario(name: str, seed: int | None = None) -> SimulationScenario:
    return SimulationScenario(name, seed=seed)


def _safe_cruise(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    distance = 7.0 + 0.6 * math.sin(t * 0.4)
    detections = []
    if int(t) % 8 in (3, 4):
        detections.append(_det("person", 0.55, width, height, 6.8, 0.42, 0.58))
    return _sample(
        ts,
        t,
        "safe_cruise",
        "SAFE CRUISE",
        distance,
        RadarData(ts, False, False, False, None, None, 0, 0),
        VoiceCommand(ts, None, 0.0),
        detections,
        "Clear road, long TOF distance, radar clear",
        width,
        height,
    )


def _pedestrian_close(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    progress = min(1.0, max(0.0, t / 12.0))
    distance = 5.5 - 4.8 * progress
    phase = "NOTICE" if distance > 3.0 else "WARNING" if distance > 1.2 else "DANGER"
    detections = [_det("person", 0.72 + 0.18 * progress, width, height, distance, 0.52, 0.62)]
    return _sample(
        ts,
        t,
        "pedestrian_close",
        phase,
        distance,
        RadarData(ts, distance < 3.0, distance < 2.5, False, distance if distance < 3.0 else None, None, 60 if distance < 3.0 else 0, 0),
        VoiceCommand(ts, None, 0.0),
        detections,
        "Front pedestrian approaches, TOF drops from notice to danger",
        width,
        height,
    )


def _rear_vehicle_approaching(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    distance = max(0.9, 6.0 - 0.32 * t)
    radar = RadarData(ts, True, True, False, distance, None, int(35 + max(0, 6 - distance) * 10), 0)
    sample = _sample(
        ts,
        t,
        "rear_vehicle_approaching",
        "REAR AWARE",
        5.8,
        radar,
        VoiceCommand(ts, "rear_view" if int(t) % 9 == 2 else None, 0.82 if int(t) % 9 == 2 else 0.0),
        [],
        "Rear vehicle closing in through blind-zone radar path",
        width,
        height,
    )
    _draw_rear_target(sample.rear_left.frame, "car", distance, left=True)
    _draw_rear_target(sample.rear_right.frame, "car", distance, left=False)
    return sample


def _blind_spot_bicycle(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    left_side = int(t // 5) % 2 == 0
    distance = 2.2 + 0.4 * math.sin(t)
    radar = RadarData(ts, True, True, False, distance, None, 72, 0)
    sample = _sample(
        ts,
        t,
        "blind_spot_bicycle",
        "BLIND SPOT WARNING",
        4.8,
        radar,
        VoiceCommand(ts, "left" if left_side else "right", 0.78),
        [],
        "Bicycle appears in left or right rear blind spot",
        width,
        height,
    )
    _draw_rear_target(sample.rear_left.frame if left_side else sample.rear_right.frame, "bicycle", distance, left=left_side)
    return sample


def _sudden_obstacle(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    distance = 6.5 if t < 4.0 else max(0.55, 0.9 + 0.08 * math.sin(t * 6.0))
    phase = "CLEAR" if t < 4.0 else "SUDDEN DANGER"
    detections = [] if t < 4.0 else [_det("person", 0.86, width, height, distance, 0.50, 0.66)]
    return _sample(
        ts,
        t,
        "sudden_obstacle",
        phase,
        distance,
        RadarData(ts, t >= 4.0, t >= 4.0, False, distance if t >= 4.0 else None, None, 88 if t >= 4.0 else 0, 0),
        VoiceCommand(ts, None, 0.0),
        detections,
        "TOF suddenly drops from far to near obstacle",
        width,
        height,
    )


def _voice_command_stop(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    command_active = 2.0 <= (t % 8.0) <= 5.0
    return _sample(
        ts,
        t,
        "voice_command_stop",
        "VOICE STOP",
        3.2,
        RadarData(ts, command_active, False, command_active, None, 3.6 if command_active else None, 0, 35 if command_active else 0),
        VoiceCommand(ts, "stop" if command_active else None, 0.93 if command_active else 0.0),
        [],
        "Voice module emits stop; fusion enters notice state through static context",
        width,
        height,
    )


def _sensor_disagreement(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    detections = [_det("person", 0.78, width, height, None, 0.48, 0.60)]
    return _sample(
        ts,
        t,
        "sensor_disagreement",
        "SENSOR DISAGREEMENT",
        7.2,
        RadarData(ts, False, False, False, None, None, 0, 0),
        VoiceCommand(ts, None, 0.0),
        detections,
        "YOLO sees a person while TOF and radar remain clear",
        width,
        height,
    )



def _front_person_close(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    sample = _pedestrian_close(ts, t, width, height)
    sample.scenario = "front_person_close"
    sample.note = "Front person close scenario using YOLO + T-MINI PLUS front sector"
    sample.lidar_scan = generate_mock_scan("front_person_close", timestamp=ts, elapsed_s=t)
    sample.lidar_summary = summarize_scan(sample.lidar_scan)
    return sample


def _rear_left_vehicle_approaching(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    sample = _rear_vehicle_approaching(ts, t, width, height)
    sample.scenario = "rear_left_vehicle_approaching"
    sample.note = "Rear-left vehicle approaches through LiDAR rear-left sector"
    sample.lidar_scan = generate_mock_scan("rear_left_vehicle_approaching", timestamp=ts, elapsed_s=t)
    sample.lidar_summary = summarize_scan(sample.lidar_scan)
    _draw_rear_target(sample.rear_left.frame, "car", sample.lidar_summary.rear_left_min_m or 2.0, left=True)
    return sample


def _rear_right_bicycle_approaching(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    sample = _blind_spot_bicycle(ts, t, width, height)
    sample.scenario = "rear_right_bicycle_approaching"
    sample.note = "Rear-right bicycle approaches through LiDAR rear-right sector"
    sample.lidar_scan = generate_mock_scan("rear_right_bicycle_approaching", timestamp=ts, elapsed_s=t)
    sample.lidar_summary = summarize_scan(sample.lidar_scan)
    _draw_rear_target(sample.rear_right.frame, "bicycle", sample.lidar_summary.rear_right_min_m or 2.0, left=False)
    return sample


def _sudden_front_obstacle(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    sample = _sudden_obstacle(ts, t, width, height)
    sample.scenario = "sudden_front_obstacle"
    sample.note = "T-MINI PLUS front sector suddenly drops to danger distance"
    sample.lidar_scan = generate_mock_scan("sudden_front_obstacle", timestamp=ts, elapsed_s=t)
    sample.lidar_summary = summarize_scan(sample.lidar_scan)
    return sample


def _head_turn_left_blindspot(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    sample = _blind_spot_bicycle(ts, t, width, height)
    sample.scenario = "head_turn_left_blindspot"
    sample.phase = "HEAD TURN LEFT"
    qx, qy, qz, qw = euler_deg_to_quaternion(sample.imu.roll, sample.imu.pitch, 36.0)
    sample.imu = ImuData(ts, sample.imu.roll, sample.imu.pitch, 36.0, qw, qx, qy, qz, sample.imu.ax, sample.imu.ay, sample.imu.az, sample.imu.gx, sample.imu.gy, sample.imu.gz)
    sample.note = "IMU yaw turns left while left blind spot has a close object"
    sample.lidar_scan = generate_mock_scan("head_turn_left_blindspot", timestamp=ts, elapsed_s=t)
    sample.lidar_summary = summarize_scan(sample.lidar_scan)
    return sample


def _noisy_lidar(ts: float, t: float, width: int, height: int) -> ScenarioSample:
    sample = _safe_cruise(ts, t, width, height)
    sample.scenario = "noisy_lidar"
    sample.phase = "NOISY LIDAR"
    sample.note = "LiDAR has invalid/noisy points; fusion should remain stable"
    sample.lidar_scan = generate_mock_scan("noisy_scan", timestamp=ts, elapsed_s=t)
    sample.lidar_summary = summarize_scan(sample.lidar_scan)
    return sample


def _lidar_scenario_for(scenario: str) -> str:
    return {
        "pedestrian_close": "front_person_close",
        "rear_vehicle_approaching": "rear_left_vehicle_approaching",
        "blind_spot_bicycle": "rear_right_bicycle_approaching",
        "sudden_obstacle": "sudden_front_obstacle",
        "sensor_disagreement": "clear_room",
    }.get(scenario, scenario)

def _sample(
    ts: float,
    t: float,
    scenario: str,
    phase: str,
    tof_distance: float,
    radar: RadarData,
    voice: VoiceCommand,
    detections: list[Detection],
    note: str,
    width: int,
    height: int,
) -> ScenarioSample:
    imu = _imu(ts, t)
    tof = TofData(ts, tof_distance, int(tof_distance * 1000), 700 + int(120 * math.sin(t)), True)
    front = _camera_frame("front_main", ts, width, height, scenario, phase, detections, rear=False)
    rear_left = _camera_frame("rear_left", ts, width, height, scenario, phase, [], rear=True)
    rear_right = _camera_frame("rear_right", ts, width, height, scenario, phase, [], rear=True)
    lidar_scan = generate_mock_scan(_lidar_scenario_for(scenario), timestamp=ts, elapsed_s=t)
    lidar_summary = summarize_scan(lidar_scan)
    return ScenarioSample(ts, scenario, phase, imu, tof, radar, voice, detections, front, rear_left, rear_right, note, lidar_scan, lidar_summary)


def _imu(ts: float, t: float) -> ImuData:
    yaw = 4.0 * math.sin(t * 0.35)
    pitch = 1.5 * math.sin(t * 0.7)
    roll = 2.5 * math.sin(t * 0.55)
    qx, qy, qz, qw = euler_deg_to_quaternion(roll, pitch, yaw)
    return ImuData(ts, roll, pitch, yaw, qw, qx, qy, qz, 0.02 * math.sin(t), 0.03 * math.cos(t * 0.7), 9.81, 0.0, 0.0, 0.0)


def _det(class_name: str, conf: float, width: int, height: int, distance: float | None, lateral: float, vertical: float) -> Detection:
    if distance is None:
        closeness = 0.25
    else:
        closeness = max(0.0, min(1.0, (6.0 - distance) / 5.5))
    box_w = width * (0.10 + 0.18 * closeness)
    box_h = height * (0.16 + 0.26 * closeness)
    cx = width * lateral
    cy = height * vertical
    return Detection(CLASS_IDS.get(class_name, 0), class_name, conf, max(0.0, cx - box_w / 2), max(0.0, cy - box_h / 2), min(width - 1.0, cx + box_w / 2), min(height - 1.0, cy + box_h / 2), distance)


def _camera_frame(source: str, ts: float, width: int, height: int, scenario: str, phase: str, detections: list[Detection], rear: bool) -> CameraFrame:
    frame = _base_frame(width, height, source, scenario, phase, rear)
    for det in detections:
        _draw_detection(frame, det)
    return CameraFrame(source, frame, ts, width, height, 20.0)


def _base_frame(width: int, height: int, source: str, scenario: str, phase: str, rear: bool) -> np.ndarray:
    cv2 = _cv2()
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    sky = (44, 58, 72) if not rear else (54, 45, 62)
    road = (42, 46, 50) if not rear else (38, 42, 46)
    frame[: height // 2] = sky
    frame[height // 2 :] = road
    horizon = int(height * (0.48 if not rear else 0.42))
    cv2.rectangle(frame, (0, horizon - 3), (width, horizon + 3), (80, 92, 96), -1)
    lane_color = (220, 230, 220) if not rear else (210, 220, 245)
    for side in (-1, 1):
        cv2.line(frame, (width // 2 + side * width // 3, height), (width // 2 + side * width // 12, horizon), lane_color, 2)
    cv2.putText(frame, f"{source.upper()} SIM", (18, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (230, 238, 242), 2, cv2.LINE_AA)
    cv2.putText(frame, phase, (18, 66), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (120, 220, 255), 2, cv2.LINE_AA)
    cv2.putText(frame, scenario, (18, height - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (180, 190, 200), 1, cv2.LINE_AA)
    return frame


def _draw_detection(frame: np.ndarray, det: Detection) -> None:
    cv2 = _cv2()
    color = (0, 220, 255) if det.distance_m and det.distance_m < 2.0 else (80, 230, 120)
    p1 = (int(det.x1), int(det.y1))
    p2 = (int(det.x2), int(det.y2))
    cv2.rectangle(frame, p1, p2, color, 2)
    dist = "" if det.distance_m is None else f" {det.distance_m:.1f}m"
    cv2.putText(frame, f"{det.class_name}{dist}", (p1[0], max(22, p1[1] - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2, cv2.LINE_AA)


def _draw_rear_target(frame: np.ndarray, label: str, distance: float, left: bool) -> None:
    cv2 = _cv2()
    h, w = frame.shape[:2]
    closeness = max(0.0, min(1.0, (6.0 - distance) / 5.5))
    cx = int(w * (0.35 if left else 0.65))
    cy = int(h * 0.62)
    bw = int(w * (0.14 + 0.10 * closeness))
    bh = int(h * (0.12 + 0.08 * closeness))
    color = (255, 190, 60)
    cv2.rectangle(frame, (cx - bw // 2, cy - bh // 2), (cx + bw // 2, cy + bh // 2), color, 3)
    cv2.putText(frame, f"{label} {distance:.1f}m", (cx - bw // 2, max(24, cy - bh // 2 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2, cv2.LINE_AA)


def _cv2():
    import cv2
    return cv2


_SCENARIOS: dict[str, Callable[[float, float, int, int], ScenarioSample]] = {
    "safe_cruise": _safe_cruise,
    "pedestrian_close": _pedestrian_close,
    "rear_vehicle_approaching": _rear_vehicle_approaching,
    "blind_spot_bicycle": _blind_spot_bicycle,
    "sudden_obstacle": _sudden_obstacle,
    "voice_command_stop": _voice_command_stop,
    "sensor_disagreement": _sensor_disagreement,
    "front_person_close": _front_person_close,
    "rear_left_vehicle_approaching": _rear_left_vehicle_approaching,
    "rear_right_bicycle_approaching": _rear_right_bicycle_approaching,
    "sudden_front_obstacle": _sudden_front_obstacle,
    "head_turn_left_blindspot": _head_turn_left_blindspot,
    "noisy_lidar": _noisy_lidar,
}
