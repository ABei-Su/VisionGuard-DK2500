from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

try:
    import serial
except Exception:  # pragma: no cover
    serial = None

from .g60_nmea import DEFAULT_G60_BAUD, DEFAULT_G60_PORT, G60Fix, G60NmeaParser


@dataclass
class G60State:
    timestamp_s: float = 0.0
    timestamp_ns: int = 0
    serial_opened: bool = False
    valid: bool = False
    fix_valid: bool = False
    fix_quality: int = 0
    rmc_status: str = ""
    latitude_deg: float | None = None
    longitude_deg: float | None = None
    altitude_m: float | None = None
    speed_mps: float | None = None
    speed_knots: float | None = None
    speed_kmh: float | None = None
    course_deg: float | None = None
    num_satellites: int | None = None
    satellites_in_view: int | None = None
    hdop: float | None = None
    pdop: float | None = None
    vdop: float | None = None
    antenna_status: str = ""
    checksum_ok_count: int = 0
    checksum_fail_count: int = 0
    sentence_counts: dict[str, int] = field(default_factory=dict)
    stale: bool = False
    age_s: float | None = None
    status_text: str = "G60_OFF"

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class G60Adapter:
    """Read-only serial adapter for G60 NMEA output."""

    def __init__(self, port: str = DEFAULT_G60_PORT, baud: int = DEFAULT_G60_BAUD, timeout: float = 0.01, stale_seconds: float = 3.0) -> None:
        self.port = port
        self.baud = int(baud)
        self.timeout = float(timeout)
        self.stale_seconds = float(stale_seconds)
        self.serial = None
        self.parser = G60NmeaParser()
        self.state = G60State(status_text="G60_OFF")
        self.last_nmea_s: float | None = None
        self.error = ""

    def open(self) -> None:
        if serial is None:
            raise RuntimeError("pyserial is not available")
        self.serial = serial.Serial(self.port, self.baud, timeout=self.timeout, write_timeout=0)
        now = time.time()
        self.state.serial_opened = True
        self.state.timestamp_s = now
        self.state.timestamp_ns = int(now * 1_000_000_000)
        self.state.status_text = "G60_WAITING"

    def close(self) -> None:
        if self.serial is not None:
            try:
                self.serial.close()
            except Exception:
                pass
        self.serial = None
        self.state.serial_opened = False

    def read_state(self, max_lines: int = 8) -> G60State:
        if self.serial is None:
            self.state.status_text = "G60_UNAVAILABLE"
            self.state.serial_opened = False
            self.state.fix_valid = False
            return self.state
        read_any = False
        for _ in range(max(1, int(max_lines))):
            try:
                raw = self.serial.readline()
            except Exception as exc:
                self.error = str(exc)
                self.state.status_text = "G60_UNAVAILABLE"
                self.state.serial_opened = False
                self.state.fix_valid = False
                return self.state
            if not raw:
                break
            read_any = True
            fix = self.parser.feed_line(raw)
            if fix is not None:
                self.last_nmea_s = time.time()
                self.state = state_from_fix(fix, serial_opened=True, stale=False, age_s=0.0)
        now = time.time()
        if self.last_nmea_s is None:
            self.state.timestamp_s = now
            self.state.timestamp_ns = int(now * 1_000_000_000)
            self.state.serial_opened = True
            self.state.status_text = "G60_WAITING" if read_any else "G60_NO_DATA"
            self.state.fix_valid = False
            return self.state
        age = now - self.last_nmea_s
        self.state.age_s = age
        if age > self.stale_seconds:
            self.state.stale = True
            self.state.status_text = "G60_STALE"
            self.state.fix_valid = False
        return self.state


def state_from_fix(fix: G60Fix, *, serial_opened: bool, stale: bool, age_s: float | None) -> G60State:
    # G60 documentation policy: GGA fix_quality > 0 OR RMC status A is a valid fix.
    fix_valid = bool(fix.rmc_status == "A" or (fix.fix_quality or 0) > 0)
    status = "G60_FIX" if fix_valid else "G60_NO_FIX"
    if stale:
        status = "G60_STALE"
        fix_valid = False
    return G60State(
        timestamp_s=fix.timestamp_s,
        timestamp_ns=int(fix.timestamp_s * 1_000_000_000),
        serial_opened=serial_opened,
        valid=True,
        fix_valid=fix_valid,
        fix_quality=fix.fix_quality,
        rmc_status=fix.rmc_status,
        latitude_deg=fix.latitude_deg if fix_valid else None,
        longitude_deg=fix.longitude_deg if fix_valid else None,
        altitude_m=fix.altitude_m if fix_valid else None,
        speed_mps=fix.speed_mps if fix_valid else None,
        speed_knots=fix.speed_knots if fix_valid else None,
        speed_kmh=fix.speed_kmh if fix_valid else None,
        course_deg=fix.course_deg if fix_valid else None,
        num_satellites=fix.num_satellites,
        satellites_in_view=fix.satellites_in_view,
        hdop=fix.hdop,
        pdop=fix.pdop,
        vdop=fix.vdop,
        antenna_status=fix.antenna_status,
        checksum_ok_count=fix.checksum_ok_count,
        checksum_fail_count=fix.checksum_fail_count,
        sentence_counts=dict(fix.raw_sentence_counts),
        stale=stale,
        age_s=age_s,
        status_text=status,
    )
