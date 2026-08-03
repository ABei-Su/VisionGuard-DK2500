from __future__ import annotations

from dataclasses import dataclass
import math
import time

from visionguard.imu.bno080 import euler_deg_to_quaternion
from visionguard.types import Detection, ImuData, RadarData, TofData, VoiceCommand


@dataclass
class ScriptedSample:
    timestamp: float
    phase: str
    imu: ImuData
    tof: TofData
    radar: RadarData
    voice: VoiceCommand
    detections: list[Detection]
    note: str


class ScriptedScenario:
    """Deterministic 30-second scenario for answer/demo videos."""

    duration_s = 30.0

    def __init__(self, start_time: float | None = None) -> None:
        self.start_time = time.time() if start_time is None else start_time

    def sample(self, elapsed_s: float | None = None, frame_width: int = 1280, frame_height: int = 720) -> ScriptedSample:
        now = time.time()
        elapsed = (now - self.start_time) if elapsed_s is None else elapsed_s
        t = elapsed % self.duration_s
        timestamp = self.start_time + elapsed
        imu = self._imu(timestamp, t)

        if t < 5.0:
            return ScriptedSample(
                timestamp,
                "SAFE",
                imu,
                TofData(timestamp, 7.5, 7500, 620, True),
                RadarData(timestamp, False, False, False, None, None, 0, 0),
                VoiceCommand(timestamp, None, 0.0),
                [],
                "Normal riding, clear surroundings",
            )
        if t < 10.0:
            distance = 5.5 - 0.25 * (t - 5.0)
            return ScriptedSample(
                timestamp,
                "NOTICE",
                imu,
                TofData(timestamp, distance, int(distance * 1000), 760, True),
                RadarData(timestamp, True, False, True, None, 4.8, 0, 42),
                VoiceCommand(timestamp, None, 0.0),
                [self._detection("car", 0.66, frame_width, frame_height, distance, lateral=0.55)],
                "Rear object appears in blind zone",
            )
        if t < 15.0:
            distance = 3.6 - 0.32 * (t - 10.0)
            return ScriptedSample(
                timestamp,
                "WARNING",
                imu,
                TofData(timestamp, distance, int(distance * 1000), 920, True),
                RadarData(timestamp, True, True, False, distance, None, 68, 0),
                VoiceCommand(timestamp, None, 0.0),
                [self._detection("motorcycle", 0.78, frame_width, frame_height, distance, lateral=0.58)],
                "Moving target is closing in",
            )
        if t < 20.0:
            distance = max(0.55, 0.95 - 0.08 * (t - 15.0))
            return ScriptedSample(
                timestamp,
                "DANGER",
                imu,
                TofData(timestamp, distance, int(distance * 1000), 1280, True),
                RadarData(timestamp, True, True, False, distance, None, 92, 0),
                VoiceCommand(timestamp, "warning_ack" if 18.0 <= t < 18.6 else None, 0.86 if 18.0 <= t < 18.6 else 0.0),
                [self._detection("person", 0.84, frame_width, frame_height, distance, lateral=0.50)],
                "Fast approach, immediate danger",
            )
        if t < 25.0:
            distance = 1.4 + 0.55 * (t - 20.0)
            return ScriptedSample(
                timestamp,
                "ACK",
                imu,
                TofData(timestamp, distance, int(distance * 1000), 980, True),
                RadarData(timestamp, True, True, False, distance, None, 58, 0),
                VoiceCommand(timestamp, "warning_ack", 0.95),
                [self._detection("bicycle", 0.76, frame_width, frame_height, distance, lateral=0.46)],
                "Rider confirms warning, target starts to leave",
            )
        distance = 4.2 + 0.65 * (t - 25.0)
        return ScriptedSample(
            timestamp,
            "RECOVERY",
            imu,
            TofData(timestamp, distance, int(distance * 1000), 650, True),
            RadarData(timestamp, False, False, False, None, None, 0, 0),
            VoiceCommand(timestamp, None, 0.0),
            [],
            "Target moved away, risk returns to safe",
        )

    def _imu(self, timestamp: float, t: float) -> ImuData:
        yaw = 5.0 * math.sin(t * 0.45)
        pitch = 2.0 * math.sin(t * 0.8)
        roll = 3.0 * math.sin(t * 0.6)
        if 14.0 <= t <= 18.0:
            yaw += 18.0 * math.sin((t - 14.0) * 2.2)
            roll += 6.0 * math.sin((t - 14.0) * 2.8)
        qx, qy, qz, qw = euler_deg_to_quaternion(roll, pitch, yaw)
        return ImuData(
            timestamp=timestamp,
            roll=roll,
            pitch=pitch,
            yaw=yaw,
            qw=qw,
            qx=qx,
            qy=qy,
            qz=qz,
            ax=0.05 * math.sin(t * 2.0),
            ay=0.04 * math.sin(t * 1.7),
            az=9.81 + 0.02 * math.sin(t * 5.0),
            gx=math.radians(roll) * 0.04,
            gy=math.radians(pitch) * 0.04,
            gz=math.radians(yaw) * 0.03,
        )

    def _detection(self, class_name: str, confidence: float, width: int, height: int, distance_m: float, lateral: float) -> Detection:
        class_map = {"person": 0, "bicycle": 1, "motorcycle": 2, "car": 3}
        closeness = max(0.0, min(1.0, (6.0 - distance_m) / 5.5))
        box_w = width * (0.10 + 0.16 * closeness)
        box_h = height * (0.16 + 0.22 * closeness)
        cx = width * lateral
        cy = height * (0.58 + 0.12 * closeness)
        return Detection(
            class_id=class_map.get(class_name, 0),
            class_name=class_name,
            confidence=confidence,
            x1=max(0.0, cx - box_w / 2.0),
            y1=max(0.0, cy - box_h / 2.0),
            x2=min(float(width - 1), cx + box_w / 2.0),
            y2=min(float(height - 1), cy + box_h / 2.0),
            distance_m=distance_m,
        )
