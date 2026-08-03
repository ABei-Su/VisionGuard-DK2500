from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

try:
    import serial
except Exception:  # pragma: no cover
    serial = None

DEFAULT_G60_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"
DEFAULT_G60_BAUD = 9600


@dataclass
class G60Fix:
    timestamp_s: float = 0.0
    fix_valid: bool = False
    latitude_deg: float | None = None
    longitude_deg: float | None = None
    altitude_m: float | None = None
    speed_knots: float | None = None
    speed_mps: float | None = None
    speed_kmh: float | None = None
    course_deg: float | None = None
    num_satellites: int | None = None
    satellites_in_view: int | None = None
    hdop: float | None = None
    pdop: float | None = None
    vdop: float | None = None
    utc_time: str = ""
    date: str = ""
    fix_quality: int = 0
    rmc_status: str = ""
    gsa_mode: str = ""
    gsa_fix_type: int | None = None
    antenna_status: str = ""
    raw_sentence_counts: dict[str, int] = field(default_factory=dict)
    checksum_ok_count: int = 0
    checksum_fail_count: int = 0
    lines_seen: int = 0
    bytes_seen: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp_s": self.timestamp_s,
            "fix_valid": self.fix_valid,
            "latitude_deg": self.latitude_deg,
            "longitude_deg": self.longitude_deg,
            "altitude_m": self.altitude_m,
            "speed_knots": self.speed_knots,
            "speed_mps": self.speed_mps,
            "speed_kmh": self.speed_kmh,
            "course_deg": self.course_deg,
            "num_satellites": self.num_satellites,
            "satellites_in_view": self.satellites_in_view,
            "hdop": self.hdop,
            "pdop": self.pdop,
            "vdop": self.vdop,
            "utc_time": self.utc_time,
            "date": self.date,
            "fix_quality": self.fix_quality,
            "rmc_status": self.rmc_status,
            "gsa_mode": self.gsa_mode,
            "gsa_fix_type": self.gsa_fix_type,
            "antenna_status": self.antenna_status,
            "raw_sentence_counts": dict(self.raw_sentence_counts),
            "checksum_ok_count": self.checksum_ok_count,
            "checksum_fail_count": self.checksum_fail_count,
            "lines_seen": self.lines_seen,
            "bytes_seen": self.bytes_seen,
        }


class G60NmeaParser:
    """Stateful NMEA0183 parser for the WHEELTEC/G60 GNSS module.

    This parser is read-only and does not send configuration commands. It accepts
    GP/GN/BD/GL talkers and keeps the latest combined fix state.
    """

    def __init__(self) -> None:
        self.fix = G60Fix(timestamp_s=time.time())
        self.sentence_counts: Counter[str] = Counter()
        self.checksum_ok_count = 0
        self.checksum_fail_count = 0
        self.lines_seen = 0
        self.bytes_seen = 0
        self.last_raw = ""

    def feed_line(self, line: str | bytes) -> G60Fix | None:
        if isinstance(line, bytes):
            self.bytes_seen += len(line)
            text = line.decode("ascii", errors="ignore").strip()
        else:
            self.bytes_seen += len(line.encode("ascii", errors="ignore"))
            text = line.strip()
        if not text:
            return None
        self.lines_seen += 1
        self.last_raw = text
        if not text.startswith("$"):
            return None
        if not nmea_checksum_ok(text):
            self.checksum_fail_count += 1
            self._sync_counters()
            return None
        self.checksum_ok_count += 1
        body = text[1:].split("*", 1)[0]
        parts = body.split(",")
        if not parts or len(parts[0]) < 3:
            self._sync_counters()
            return None
        sentence_type = parts[0][-3:].upper()
        talker = parts[0][:-3].upper()
        key = f"{talker}{sentence_type}"
        self.sentence_counts[key] += 1
        self.sentence_counts[sentence_type] += 1
        self.fix.timestamp_s = time.time()
        if sentence_type == "GGA":
            self._parse_gga(parts)
        elif sentence_type == "RMC":
            self._parse_rmc(parts)
        elif sentence_type == "GSA":
            self._parse_gsa(parts)
        elif sentence_type == "GSV":
            self._parse_gsv(parts)
        elif sentence_type == "VTG":
            self._parse_vtg(parts)
        elif sentence_type == "ZDA":
            self._parse_zda(parts)
        elif sentence_type == "TXT":
            self._parse_txt(parts)
        self._sync_counters()
        return self.fix

    def _sync_counters(self) -> None:
        self.fix.raw_sentence_counts = dict(self.sentence_counts)
        self.fix.checksum_ok_count = self.checksum_ok_count
        self.fix.checksum_fail_count = self.checksum_fail_count
        self.fix.lines_seen = self.lines_seen
        self.fix.bytes_seen = self.bytes_seen

    def _parse_gga(self, parts: list[str]) -> None:
        self.fix.utc_time = _get(parts, 1) or self.fix.utc_time
        lat = convert_nmea_latlon(_get(parts, 2), _get(parts, 3))
        lon = convert_nmea_latlon(_get(parts, 4), _get(parts, 5))
        if lat is not None:
            self.fix.latitude_deg = lat
        if lon is not None:
            self.fix.longitude_deg = lon
        self.fix.fix_quality = _int(_get(parts, 6)) or 0
        self.fix.fix_valid = self.fix.fix_quality > 0 or self.fix.rmc_status == "A"
        self.fix.num_satellites = _int(_get(parts, 7))
        self.fix.hdop = _float(_get(parts, 8))
        self.fix.altitude_m = _float(_get(parts, 9))

    def _parse_rmc(self, parts: list[str]) -> None:
        self.fix.utc_time = _get(parts, 1) or self.fix.utc_time
        self.fix.rmc_status = _get(parts, 2).upper() or self.fix.rmc_status
        lat = convert_nmea_latlon(_get(parts, 3), _get(parts, 4))
        lon = convert_nmea_latlon(_get(parts, 5), _get(parts, 6))
        if lat is not None:
            self.fix.latitude_deg = lat
        if lon is not None:
            self.fix.longitude_deg = lon
        self.fix.speed_knots = _float(_get(parts, 7))
        self.fix.speed_mps = self.fix.speed_knots * 0.514444 if self.fix.speed_knots is not None else self.fix.speed_mps
        self.fix.speed_kmh = self.fix.speed_knots * 1.852 if self.fix.speed_knots is not None else self.fix.speed_kmh
        self.fix.course_deg = _float(_get(parts, 8)) if _get(parts, 8) else self.fix.course_deg
        self.fix.date = _get(parts, 9) or self.fix.date
        self.fix.fix_valid = self.fix.rmc_status == "A" or self.fix.fix_quality > 0

    def _parse_gsa(self, parts: list[str]) -> None:
        self.fix.gsa_mode = _get(parts, 1) or self.fix.gsa_mode
        self.fix.gsa_fix_type = _int(_get(parts, 2))
        self.fix.pdop = _float(_get(parts, 15))
        self.fix.hdop = _float(_get(parts, 16)) or self.fix.hdop
        self.fix.vdop = _float(_get(parts, 17))

    def _parse_gsv(self, parts: list[str]) -> None:
        sats = _int(_get(parts, 3))
        if sats is not None:
            self.fix.satellites_in_view = sats

    def _parse_vtg(self, parts: list[str]) -> None:
        self.fix.course_deg = _float(_get(parts, 1)) if _get(parts, 1) else self.fix.course_deg
        self.fix.speed_knots = _float(_get(parts, 5)) if _get(parts, 5) else self.fix.speed_knots
        self.fix.speed_kmh = _float(_get(parts, 7)) if _get(parts, 7) else self.fix.speed_kmh
        self.fix.speed_mps = self.fix.speed_kmh / 3.6 if self.fix.speed_kmh is not None else self.fix.speed_mps

    def _parse_zda(self, parts: list[str]) -> None:
        self.fix.utc_time = _get(parts, 1) or self.fix.utc_time
        day, month, year = _get(parts, 2), _get(parts, 3), _get(parts, 4)
        if day and month and year:
            self.fix.date = f"{year}-{month}-{day}"

    def _parse_txt(self, parts: list[str]) -> None:
        message = ",".join(parts[4:]).strip() if len(parts) > 4 else ""
        if message:
            self.fix.antenna_status = message


def read_g60_lines(port: str = DEFAULT_G60_PORT, baud: int = DEFAULT_G60_BAUD, timeout: float = 0.5):
    if serial is None:
        raise RuntimeError("pyserial is not available")
    ser = serial.Serial(port, int(baud), timeout=float(timeout), write_timeout=0)
    try:
        while True:
            yield ser.readline()
    finally:
        ser.close()


def nmea_checksum_ok(sentence: str) -> bool:
    text = sentence.strip()
    if not text.startswith("$") or "*" not in text:
        return False
    try:
        body, expected = text[1:].split("*", 1)
        expected = expected[:2]
        checksum = 0
        for ch in body:
            checksum ^= ord(ch)
        return checksum == int(expected, 16)
    except Exception:
        return False


def append_nmea_checksum(body: str) -> str:
    clean = body[1:] if body.startswith("$") else body
    clean = clean.split("*", 1)[0]
    checksum = 0
    for ch in clean:
        checksum ^= ord(ch)
    return f"${clean}*{checksum:02X}"


def convert_nmea_latlon(value: str, hemisphere: str) -> float | None:
    if not value or not hemisphere:
        return None
    try:
        raw = float(value)
        degrees = int(raw // 100)
        minutes = raw - degrees * 100
        out = degrees + minutes / 60.0
        if hemisphere.upper() in {"S", "W"}:
            out = -out
        return out
    except Exception:
        return None


def _get(parts: list[str], idx: int) -> str:
    return parts[idx] if idx < len(parts) else ""


def _float(value: str) -> float | None:
    try:
        return float(value)
    except Exception:
        return None


def _int(value: str) -> int | None:
    try:
        return int(value)
    except Exception:
        return None
