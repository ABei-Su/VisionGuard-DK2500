from __future__ import annotations

from .parsers import parse_h30_text, parse_wit55_buffer


def detect_h30_protocol(raw: bytes) -> str:
    if not raw:
        return "unknown"
    text = raw.decode("utf-8", errors="ignore")
    if "$GPG" in text or "$GNG" in text or "$BD" in text:
        return "gps_nmea_not_imu"
    for line in text.splitlines():
        if parse_h30_text(line, source_port="probe") is not None:
            sample = parse_h30_text(line, source_port="probe")
            return sample.protocol if sample else "wheeltec_text"
    samples, _ = parse_wit55_buffer(raw, source_port="probe")
    if samples:
        return "wit55"
    if any(token in text.lower() for token in ("yaw", "pitch", "roll", "angle")):
        return "wheeltec_text"
    return "unknown_protocol"



def detect_h30_protocol_details(raw: bytes) -> tuple[str, str]:
    """Return (protocol, confidence) for probe reports without throwing on noisy bytes."""
    try:
        protocol = detect_h30_protocol(raw)
    except Exception:
        return "unknown_protocol", "UNKNOWN"
    if protocol in {"json", "wit55"}:
        return protocol, "HIGH"
    if protocol in {"csv", "wheeltec_text"}:
        return protocol, "MEDIUM"
    if protocol == "gps_nmea_not_imu":
        return protocol, "HIGH"
    return protocol, "UNKNOWN"
