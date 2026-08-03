"""Read-only G60 NMEA0183 parsing helpers.

This module parses received NMEA lines only. It never writes serial commands,
changes baud rate, saves configuration, starts the receiver, or upgrades
firmware. Indoor no-fix is expected and contributes no risk.
"""

from __future__ import annotations

import glob
import math
import os
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List

DEFAULT_G60_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"
DEFAULT_G60_BAUD = 9600
G60_BAUD_CANDIDATES = [9600, 115200, 57600, 38400, 19200, 4800]
G60_BY_ID_PATTERNS = ("1a86", "CH9102", "CH343", "USB_Single_Serial", "5A9B010507", "gnss", "gps")
KNOWN_NON_G60_SERIALS = {
    "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0",
    "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00",
}


def candidate_g60_ports(preferred: str | None = None, *, include_tty_probe: bool = True) -> List[str]:
    ordered: List[str] = []
    for item in (preferred, os.environ.get("G60_PORT"), "/dev/wheeltec_gnss", "/dev/wheeltec_gps", DEFAULT_G60_PORT):
        if item and item not in ordered:
            ordered.append(item)
    for path in sorted(glob.glob("/dev/serial/by-id/*")):
        name = Path(path).name
        if path in KNOWN_NON_G60_SERIALS:
            continue
        if any(pat.lower() in name.lower() for pat in G60_BY_ID_PATTERNS) and path not in ordered:
            ordered.append(path)
    if include_tty_probe:
        for path in sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*")):
            if path not in ordered:
                ordered.append(path)
    return ordered


def resolve_g60_port(preferred: str | None = None, *, include_tty_probe: bool = True) -> str:
    for path in candidate_g60_ports(preferred, include_tty_probe=include_tty_probe):
        try:
            if Path(path).exists():
                return path
        except Exception:
            continue
    return preferred or os.environ.get("G60_PORT") or DEFAULT_G60_PORT


def empty_g60_state() -> Dict[str, Any]:
    return {
        "module_online": True,
        "serial_open": False,
        "nmea_online": False,
        "fix_valid": False,
        "fix_source": None,
        "truth_label": "G60_NO_FIX",
        "fix_quality": 0,
        "rmc_status": "V",
        "gsa_fix_type": None,
        "utc_time": "",
        "date": "",
        "lat": None,
        "lon": None,
        "latitude_deg": None,
        "longitude_deg": None,
        "altitude_m": None,
        "satellites_used": 0,
        "num_satellites": 0,
        "satellites_visible": 0,
        "satellites_in_view": 0,
        "satellites_visible_by_talker": {},
        "hdop": None,
        "pdop": None,
        "vdop": None,
        "speed_mps": None,
        "speed_knots": None,
        "speed_kmh": None,
        "course_deg": None,
        "course_display_only": True,
        "antenna_status": "UNKNOWN",
        "indoor_no_fix_is_ok": True,
        "no_fix_no_risk": True,
        "risk_contribution": 0.0,
        "source": "read_only_nmea",
        "protocol": "NMEA0183",
        "serial_params": "9600 8N1",
        "serial_write_enabled": False,
        "write_commands_enabled": False,
        "no_pcas_casic_commands": True,
        "no_auto_baud_change": True,
        "no_auto_save_config": True,
        "sentence_counts": {},
        "checksum_ok_count": 0,
        "checksum_bad_count": 0,
        "checksum_fail_count": 0,
        "bytes_count": 0,
        "lines_count": 0,
        "nmea_rx_count": 0,
        "last_sentences": {},
        "latest_sentence_types": [],
        "last_sentence_type": None,
        "last_update_ts": None,
        "first_fix_time": None,
        "last_fix_ts": None,
        "fix_valid_samples": 0,
        "distance_m": 0.0,
        "max_speed_kmh": 0.0,
        "latest_fix_age_s": None,
        "local_track_xy_m": [],
        "track_origin": None,
        "last_error": "",
    }


def initial_g60_state() -> Dict[str, Any]:
    return empty_g60_state()


def nmea_checksum_ok(line: str) -> bool:
    text = line.strip()
    if not text.startswith("$") or "*" not in text:
        return False
    try:
        body, expected = text[1:].split("*", 1)
        checksum = 0
        for ch in body:
            checksum ^= ord(ch)
        return checksum == int(expected[:2], 16)
    except Exception:
        return False


def parse_nmea_line(line: str | bytes) -> Dict[str, Any]:
    text = line.decode("ascii", errors="ignore").strip() if isinstance(line, bytes) else str(line).strip()
    result: Dict[str, Any] = {"raw": text, "valid": False, "checksum_ok": False, "talker": "", "type": "", "fields": [], "data": {}, "error": ""}
    if not text:
        result["error"] = "EMPTY_LINE"; return result
    if not text.startswith("$"):
        result["error"] = "NOT_NMEA"; return result
    if "*" not in text:
        result["error"] = "MISSING_CHECKSUM"; return result
    if not nmea_checksum_ok(text):
        result["error"] = "CHECKSUM_FAILED"; return result
    body = text[1:].split("*", 1)[0]
    parts = body.split(",")
    if not parts or len(parts[0]) < 5:
        result["error"] = "BAD_SENTENCE_ID"; return result
    sentence_id = parts[0].upper()
    talker, typ = sentence_id[:-3], sentence_id[-3:]
    fields = parts[1:]
    result.update({"valid": True, "checksum_ok": True, "talker": talker, "type": typ, "fields": fields})
    parsers = {"GGA": parse_gga, "RMC": parse_rmc, "GSA": parse_gsa, "GSV": parse_gsv, "VTG": parse_vtg, "TXT": parse_txt}
    result["data"] = parsers.get(typ, lambda _: {})(fields)
    return result


def parse_gga(fields: List[str]) -> Dict[str, Any]:
    if len(fields) < 9:
        return {"incomplete": True, "sentence": "GGA"}
    fix_quality = _int(_get(fields, 5), 0)
    lat = _latlon(_get(fields, 1), _get(fields, 2))
    lon = _latlon(_get(fields, 3), _get(fields, 4))
    return {"utc_time": _get(fields, 0), "fix_quality": fix_quality, "satellites_used": _int(_get(fields, 6), 0), "hdop": _float(_get(fields, 7)), "altitude_m": _float(_get(fields, 8)), "fix_valid_by_gga": fix_quality > 0, "lat": lat if fix_quality > 0 else None, "lon": lon if fix_quality > 0 else None}


def parse_rmc(fields: List[str]) -> Dict[str, Any]:
    if len(fields) < 9:
        return {"incomplete": True, "sentence": "RMC", "rmc_status": (_get(fields, 1) or "").upper()}
    status = (_get(fields, 1) or "").upper()
    speed_knots = _float(_get(fields, 6))
    lat = _latlon(_get(fields, 2), _get(fields, 3))
    lon = _latlon(_get(fields, 4), _get(fields, 5))
    return {"utc_time": _get(fields, 0), "rmc_status": status, "fix_valid_by_rmc": status == "A", "speed_knots": speed_knots, "speed_kmh": speed_knots * 1.852 if speed_knots is not None else None, "speed_mps": speed_knots * 0.514444 if speed_knots is not None else None, "course_deg": _float(_get(fields, 7)), "date": _get(fields, 8), "lat": lat if status == "A" else None, "lon": lon if status == "A" else None}


def parse_gsa(fields: List[str]) -> Dict[str, Any]:
    fix_type = _int(_get(fields, 1))
    if len(fields) < 17:
        return {"incomplete": True, "sentence": "GSA", "gsa_fix_type": fix_type}
    return {"gsa_mode": _get(fields, 0), "gsa_fix_type": fix_type, "no_fix_by_gsa": fix_type == 1, "pdop": _float(_get(fields, 14)), "hdop": _float(_get(fields, 15)), "vdop": _float(_get(fields, 16))}


def parse_gsv(fields: List[str]) -> Dict[str, Any]:
    if len(fields) < 3:
        return {"incomplete": True, "sentence": "GSV"}
    return {"gsv_total_messages": _int(_get(fields, 0)), "gsv_message_index": _int(_get(fields, 1)), "satellites_visible": _int(_get(fields, 2), 0)}


def parse_vtg(fields: List[str]) -> Dict[str, Any]:
    if len(fields) < 7:
        return {"incomplete": True, "sentence": "VTG"}
    speed_knots = _float(_get(fields, 4)); speed_kmh = _float(_get(fields, 6))
    return {"course_deg": _float(_get(fields, 0)), "speed_knots": speed_knots, "speed_kmh": speed_kmh, "speed_mps": speed_kmh / 3.6 if speed_kmh is not None else (speed_knots * 0.514444 if speed_knots is not None else None), "course_display_only": True}


def parse_txt(fields: List[str]) -> Dict[str, Any]:
    message = ",".join(f for f in fields[3:] if f).strip() if len(fields) >= 4 else ",".join(fields).strip()
    upper = message.upper(); antenna = None
    if "ANTENNA" in upper:
        if "OK" in upper: antenna = "ANTENNA OK"
        elif "OPEN" in upper: antenna = "ANTENNA OPEN"
        elif "SHORT" in upper: antenna = "ANTENNA SHORT"
    return {"txt_message": message, "antenna_status": antenna or message or "UNKNOWN"}


def update_g60_state(state: Dict[str, Any] | None, parsed_sentence: Dict[str, Any]) -> Dict[str, Any]:
    out = deepcopy(state) if isinstance(state, dict) else initial_g60_state()
    raw = parsed_sentence.get("raw", "")
    out["bytes_count"] = int(out.get("bytes_count", 0)) + len(str(raw).encode("ascii", errors="ignore"))
    out["lines_count"] = int(out.get("lines_count", 0)) + (1 if raw else 0)
    if not parsed_sentence.get("checksum_ok"):
        out["module_online"] = True
        out["checksum_fail_count"] = int(out.get("checksum_fail_count", 0)) + 1
        out["checksum_bad_count"] = int(out.get("checksum_bad_count", 0)) + 1
        out["last_error"] = parsed_sentence.get("error", "CHECKSUM_FAILED")
        return _finalize_fix_flags(out)
    out["module_online"] = True; out["nmea_online"] = True
    out["checksum_ok_count"] = int(out.get("checksum_ok_count", 0)) + 1
    out["nmea_rx_count"] = int(out.get("nmea_rx_count", 0)) + 1
    typ = str(parsed_sentence.get("type") or "").upper(); talker = str(parsed_sentence.get("talker") or "").upper()
    out["last_sentence_type"] = typ; out["last_update_ts"] = datetime.now().isoformat(timespec="seconds")
    counts = dict(out.get("sentence_counts") or {}); counts[typ] = int(counts.get(typ, 0)) + 1; out["sentence_counts"] = counts
    latest = list(out.get("latest_sentence_types") or []); latest.append(f"{talker}{typ}" if talker else typ); out["latest_sentence_types"] = latest[-8:]
    out.setdefault("last_sentences", {})[typ] = raw
    data = parsed_sentence.get("data") or {}
    if data.get("incomplete"):
        out["last_error"] = f"INCOMPLETE_{typ}"; return _finalize_fix_flags(out)
    if typ == "GGA":
        out["utc_time"] = data.get("utc_time") or out.get("utc_time") or ""
        out["fix_quality"] = int(data.get("fix_quality") or 0)
        out["satellites_used"] = int(data.get("satellites_used") or 0); out["num_satellites"] = out["satellites_used"]
        if data.get("hdop") is not None: out["hdop"] = data.get("hdop")
        if data.get("fix_valid_by_gga"):
            out["lat"] = data.get("lat"); out["lon"] = data.get("lon"); out["latitude_deg"] = data.get("lat"); out["longitude_deg"] = data.get("lon")
            out["altitude_m"] = data.get("altitude_m"); out["fix_source"] = "GGA"
    elif typ == "RMC":
        out["utc_time"] = data.get("utc_time") or out.get("utc_time") or ""; out["date"] = data.get("date") or out.get("date") or ""
        out["rmc_status"] = data.get("rmc_status") or out.get("rmc_status") or "V"; out["course_deg"] = data.get("course_deg")
        if data.get("speed_kmh") is not None: out["speed_kmh"] = data.get("speed_kmh")
        if data.get("fix_valid_by_rmc"):
            out["lat"] = data.get("lat"); out["lon"] = data.get("lon"); out["latitude_deg"] = data.get("lat"); out["longitude_deg"] = data.get("lon")
            out["speed_mps"] = data.get("speed_mps"); out["speed_knots"] = data.get("speed_knots"); out["fix_source"] = "RMC"
        else:
            out["speed_mps"] = None; out["speed_knots"] = None
    elif typ == "GSA":
        out["gsa_fix_type"] = data.get("gsa_fix_type")
        for key in ("pdop", "hdop", "vdop"):
            if data.get(key) is not None: out[key] = data.get(key)
    elif typ == "GSV":
        out["satellites_visible"] = int(data.get("satellites_visible") or 0); out["satellites_in_view"] = out["satellites_visible"]
        by_talker = dict(out.get("satellites_visible_by_talker") or {})
        if talker: by_talker[talker] = out["satellites_visible"]
        out["satellites_visible_by_talker"] = by_talker
    elif typ == "VTG":
        out["course_deg"] = data.get("course_deg"); out["speed_mps"] = data.get("speed_mps"); out["speed_knots"] = data.get("speed_knots"); out["speed_kmh"] = data.get("speed_kmh")
    elif typ == "TXT" and data.get("antenna_status"):
        out["antenna_status"] = data.get("antenna_status")
    out["last_error"] = ""
    return _finalize_fix_flags(out)


def update_from_lines(lines: Iterable[str]) -> Dict[str, Any]:
    state = initial_g60_state()
    for line in lines:
        state = update_g60_state(state, parse_nmea_line(line))
    return state


def _finalize_fix_flags(out: Dict[str, Any]) -> Dict[str, Any]:
    gga_fix = int(out.get("fix_quality") or 0) > 0
    rmc_fix = str(out.get("rmc_status") or "").upper() == "A"
    fix_valid = bool(gga_fix or rmc_fix)
    out["fix_valid"] = fix_valid
    if fix_valid:
        out["truth_label"] = "G60_FIX"
        if not out.get("fix_source"): out["fix_source"] = "GGA" if gga_fix else "RMC"
        out["latitude_deg"] = out.get("lat"); out["longitude_deg"] = out.get("lon")
        now = datetime.now().isoformat(timespec="seconds")
        if not out.get("first_fix_time"): out["first_fix_time"] = now
        out["last_fix_ts"] = now; out["fix_valid_samples"] = int(out.get("fix_valid_samples", 0)) + 1
        _update_track(out)
    else:
        out["truth_label"] = "G60_NO_FIX"; out["fix_source"] = None
        out["lat"] = None; out["lon"] = None; out["latitude_deg"] = None; out["longitude_deg"] = None; out["altitude_m"] = None
    out["course_display_only"] = True; out["indoor_no_fix_is_ok"] = True; out["no_fix_no_risk"] = True; out["risk_contribution"] = 0.0
    out["serial_write_enabled"] = False; out["write_commands_enabled"] = False
    out["checksum_bad_count"] = int(out.get("checksum_bad_count", out.get("checksum_fail_count", 0)) or 0)
    return out


def _update_track(out: Dict[str, Any]) -> None:
    lat = _float(out.get("lat")); lon = _float(out.get("lon"))
    if lat is None or lon is None: return
    origin = out.get("track_origin")
    if not isinstance(origin, dict) or origin.get("lat") is None or origin.get("lon") is None:
        origin = {"lat": lat, "lon": lon}; out["track_origin"] = origin
    x_m, y_m = _local_xy_m(float(origin["lat"]), float(origin["lon"]), lat, lon)
    track = list(out.get("local_track_xy_m") or [])
    if not track or abs(track[-1][0] - x_m) > 0.2 or abs(track[-1][1] - y_m) > 0.2:
        if track:
            px, py = track[-1]; out["distance_m"] = round(float(out.get("distance_m") or 0.0) + math.hypot(x_m - px, y_m - py), 3)
        track.append([round(x_m, 3), round(y_m, 3)]); out["local_track_xy_m"] = track[-500:]
    speed_kmh = _float(out.get("speed_kmh"))
    if speed_kmh is None:
        speed_mps = _float(out.get("speed_mps")); speed_kmh = speed_mps * 3.6 if speed_mps is not None else None
    if speed_kmh is not None: out["max_speed_kmh"] = round(max(float(out.get("max_speed_kmh") or 0.0), speed_kmh), 3)


def _local_xy_m(lat0: float, lon0: float, lat: float, lon: float) -> tuple[float, float]:
    r = 6371000.0
    x = math.radians(lon - lon0) * r * math.cos(math.radians(lat0))
    y = math.radians(lat - lat0) * r
    return x, y


def _get(fields: List[str], idx: int) -> str:
    return fields[idx] if idx < len(fields) else ""


def _float(value: Any) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except Exception:
        return None


def _int(value: Any, default: int | None = None) -> int | None:
    try:
        return int(value) if value not in (None, "") else default
    except Exception:
        return default


def _latlon(value: str, hemisphere: str) -> float | None:
    if not value or not hemisphere:
        return None
    try:
        raw = float(value)
        deg = int(raw // 100)
        minutes = raw - deg * 100
        out = deg + minutes / 60.0
        if hemisphere.upper() in {"S", "W"}: out = -out
        return out
    except Exception:
        return None
