from __future__ import annotations

from .types import GpsSample


class GpsFilter:
    def __init__(self) -> None:
        self.last: GpsSample | None = None

    def update(self, sample: GpsSample | None) -> GpsSample | None:
        if sample is None:
            return self.last
        if self.last:
            if sample.latitude is None:
                sample.latitude = self.last.latitude
            if sample.longitude is None:
                sample.longitude = self.last.longitude
            if sample.speed_kmh is None:
                sample.speed_kmh = self.last.speed_kmh
            if sample.course_deg is None:
                sample.course_deg = self.last.course_deg
            if sample.satellites is None:
                sample.satellites = self.last.satellites
            if sample.hdop is None:
                sample.hdop = self.last.hdop
            sample.fix_valid = sample.fix_valid or self.last.fix_valid
        self.last = sample
        return sample
