from __future__ import annotations

from dataclasses import dataclass

from .types import UsbImuSample


@dataclass
class FilteredUsbImuState:
    yaw_deg: float | None = None
    pitch_deg: float | None = None
    roll_deg: float | None = None
    status: str = "OFF"


class UsbImuFilter:
    def __init__(self, alpha: float = 0.65) -> None:
        self.alpha = float(alpha)
        self.state = FilteredUsbImuState(status="OFF")

    def update(self, sample: UsbImuSample | None) -> FilteredUsbImuState:
        if sample is None or sample.status != "OK":
            self.state.status = "LOST" if self.state.status != "OFF" else "OFF"
            return self.state
        self.state.yaw_deg = self._smooth(self.state.yaw_deg, sample.yaw_deg)
        self.state.pitch_deg = self._smooth(self.state.pitch_deg, sample.pitch_deg)
        self.state.roll_deg = self._smooth(self.state.roll_deg, sample.roll_deg)
        self.state.status = "OK" if self.state.yaw_deg is not None else "PARTIAL"
        return self.state

    def _smooth(self, old: float | None, new: float | None) -> float | None:
        if new is None:
            return old
        if old is None:
            return float(new)
        return self.alpha * old + (1.0 - self.alpha) * float(new)
