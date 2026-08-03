from __future__ import annotations

import time
from typing import Any

from .types import GpsSample


def parse_nmea_sentence(sentence: str, source_port: str = "") -> GpsSample | None:
    text = sentence.strip()
    if not text.startswith("$"):
        return None
    if not nmea_checksum_ok(text):
        return None
    body = text[1:].split("*", 1)[0]
    parts = body.split(",")
    if not parts:
        return None
    kind = parts[0][-3:].upper()
    talker = parts[0][:-3]
    now = time.time()
    if kind == "GGA":
        return _parse_gga(parts, now, source_port, text)
    if kind == "RMC":
        return _parse_rmc(parts, now, source_port, text)
    if kind == "VTG":
        return _parse_vtg(parts, now, source_port, text)
    if kind == "GSA":
        return _parse_gsa(parts, now, source_port, text)
    if kind == "GSV":
        return _parse_gsv(parts, now, source_port, text)
    return None


def has_nmea(raw: bytes | str) -> bool:
    text = raw.decode("ascii", errors="ignore") if isinstance(raw, bytes) else raw
    return any(token in text for token in ("$GPGGA", "$GNGGA", "$BDGGA", "$GPRMC", "$GNRMC", "$BDRMC", "$GPVTG", "$GNVTG", "$BDGSA", "$GNGSA", "$GPGSA", "$GPGSV", "$GNGSV"))


def nmea_checksum_ok(sentence: str) -> bool:
    text = sentence.strip()
    if "*" not in text:
        return True
    try:
        body, expected = text[1:].split("*", 1)
        expected = expected[:2]
        checksum = 0
        for ch in body:
            checksum ^= ord(ch)
        return checksum == int(expected, 16)
    except Exception:
        return False


def gps_quality(sample: GpsSample | None) -> str:
    if sample is None:
        return "NO_DATA"
    if not sample.fix_valid:
        return "CONNECTED_NO_FIX"
    if sample.altitude_m is not None and (sample.fix_quality or 0) >= 1:
        return "FIX_3D"
    return "FIX_2D"


def _parse_gga(parts: list[str], now: float, port: str, raw: str) -> GpsSample:
    return GpsSample(
        timestamp=now,
        utc_time=_get(parts, 1),
        latitude=_coord(_get(parts, 2), _get(parts, 3)),
        longitude=_coord(_get(parts, 4), _get(parts, 5)),
        fix_quality=_int(_get(parts, 6)),
        fix_valid=(_int(_get(parts, 6)) or 0) > 0,
        satellites=_int(_get(parts, 7)),
        hdop=_float(_get(parts, 8)),
        altitude_m=_float(_get(parts, 9)),
        source_port=port,
        raw_sentence=raw,
    )


def _parse_rmc(parts: list[str], now: float, port: str, raw: str) -> GpsSample:
    valid = _get(parts, 2).upper() == "A"
    speed_knots = _float(_get(parts, 7))
    return GpsSample(
        timestamp=now,
        utc_time=_get(parts, 1),
        latitude=_coord(_get(parts, 3), _get(parts, 4)),
        longitude=_coord(_get(parts, 5), _get(parts, 6)),
        speed_kmh=speed_knots * 1.852 if speed_knots is not None else None,
        course_deg=_float(_get(parts, 8)),
        fix_valid=valid,
        source_port=port,
        raw_sentence=raw,
    )


def _parse_vtg(parts: list[str], now: float, port: str, raw: str) -> GpsSample:
    return GpsSample(timestamp=now, course_deg=_float(_get(parts, 1)), speed_kmh=_float(_get(parts, 7)), fix_valid=False, source_port=port, raw_sentence=raw)


def _parse_gsa(parts: list[str], now: float, port: str, raw: str) -> GpsSample:
    return GpsSample(timestamp=now, pdop=_float(_get(parts, 15)), hdop=_float(_get(parts, 16)), vdop=_float(_get(parts, 17)), source_port=port, raw_sentence=raw)


def _parse_gsv(parts: list[str], now: float, port: str, raw: str) -> GpsSample:
    return GpsSample(timestamp=now, satellites=_int(_get(parts, 3)), source_port=port, raw_sentence=raw)


def _coord(value: str, hemi: str) -> float | None:
    if not value or not hemi:
        return None
    try:
        raw = float(value)
        deg = int(raw // 100)
        minutes = raw - deg * 100
        result = deg + minutes / 60.0
        if hemi.upper() in {"S", "W"}:
            result = -result
        return result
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
