from __future__ import annotations

import time
from dataclasses import dataclass

from .imu_calibration import ImuZeroOffset
from .types import ImuSample


@dataclass
class FilteredImuState:
    timestamp: float = 0.0
    yaw_deg: float | None = None
    pitch_deg: float | None = None
    roll_deg: float | None = None
    ax_mps2: float | None = None
    ay_mps2: float | None = None
    az_mps2: float | None = None
    status: str = "UNKNOWN"
    valid: bool = False


class ImuOrientationFilter:
    def __init__(self, alpha: float = 0.72, max_jump_deg: float = 90.0, timeout_s: float = 1.0, zero_offset: ImuZeroOffset | None = None) -> None:
        self.alpha = float(alpha)
        self.max_jump_deg = float(max_jump_deg)
        self.timeout_s = float(timeout_s)
        self.zero_offset = zero_offset or ImuZeroOffset()
        self.state = FilteredImuState()

    def update(self, sample: ImuSample | None, now: float | None = None) -> FilteredImuState:
        now = time.time() if now is None else now
        if sample is None:
            if self.state.timestamp and now - self.state.timestamp > self.timeout_s:
                self.state.valid = False
                self.state.status = "TIMEOUT"
            return self.state
        yaw, pitch, roll = self.zero_offset.apply(sample.yaw_deg, sample.pitch_deg, sample.roll_deg)
        self.state.timestamp = sample.timestamp
        self.state.status = sample.status
        self.state.ax_mps2 = sample.ax_mps2
        self.state.ay_mps2 = sample.ay_mps2
        self.state.az_mps2 = sample.az_mps2
        self.state.yaw_deg = self._smooth_angle(self.state.yaw_deg, yaw)
        self.state.pitch_deg = self._smooth_scalar(self.state.pitch_deg, pitch)
        self.state.roll_deg = self._smooth_scalar(self.state.roll_deg, roll)
        self.state.valid = yaw is not None and pitch is not None and roll is not None and sample.status == "OK"
        return self.state

    def zero_from_sample(self, sample: ImuSample) -> ImuZeroOffset:
        self.zero_offset = ImuZeroOffset(sample.yaw_deg or 0.0, sample.pitch_deg or 0.0, sample.roll_deg or 0.0)
        self.state = FilteredImuState()
        return self.zero_offset

    def _smooth_scalar(self, old: float | None, new: float | None) -> float | None:
        if new is None:
            return old
        if old is None or abs(new - old) > self.max_jump_deg:
            return float(new)
        return self.alpha * old + (1.0 - self.alpha) * float(new)

    def _smooth_angle(self, old: float | None, new: float | None) -> float | None:
        if new is None:
            return old
        if old is None:
            return float(new)
        delta = new - old
        while delta <= -180.0:
            delta += 360.0
        while delta > 180.0:
            delta -= 360.0
        if abs(delta) > self.max_jump_deg:
            return float(new)
        return _wrap(old + (1.0 - self.alpha) * delta)


def _wrap(value: float) -> float:
    while value <= -180.0:
        value += 360.0
    while value > 180.0:
        value -= 360.0
    return value
