#!/usr/bin/env python3
"""Read-only WHEELTEC G60 live fix probe."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

try:
    import serial  # type: ignore
except Exception:
    serial = None  # type: ignore

from visionguard.sensors.g60_nmea import (
    DEFAULT_G60_BAUD,
    G60_BAUD_CANDIDATES,
    candidate_g60_ports,
    initial_g60_state,
    parse_nmea_line,
    resolve_g60_port,
    update_g60_state,
)

KNOWN_TYPES = {"GGA", "RMC", "GSA", "GSV", "VTG", "TXT", "ZDA"}


def _is_nmea(raw: bytes) -> bool:
    text = raw.decode("ascii", errors="ignore").strip()
    return text.startswith("$") and len(text.split(",", 1)[0]) >= 6 and text.split(",", 1)[0][-3:].upper() in KNOWN_TYPES


def _json_default(value: Any) -> Any:
    try:
        return value.__dict__
    except Exception:
        return str(value)


def _state_row(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "truth_label": state.get("truth_label"),
        "fix_valid": state.get("fix_valid"),
        "utc_time": state.get("utc_time"),
        "latitude_deg": state.get("latitude_deg"),
        "longitude_deg": state.get("longitude_deg"),
        "altitude_m": state.get("altitude_m"),
        "fix_quality": state.get("fix_quality"),
        "rmc_status": state.get("rmc_status"),
        "num_satellites": state.get("num_satellites") or state.get("satellites_used"),
        "satellites_in_view": state.get("satellites_in_view") or state.get("satellites_visible"),
        "hdop": state.get("hdop"),
        "pdop": state.get("pdop"),
        "vdop": state.get("vdop"),
        "speed_kmh": state.get("speed_kmh"),
        "speed_mps": state.get("speed_mps"),
        "course_deg": state.get("course_deg"),
        "distance_m": state.get("distance_m"),
        "max_speed_kmh": state.get("max_speed_kmh"),
    }


def _summary_payload(state: dict[str, Any], *, port: str, baud: int, serial_open: bool, elapsed_s: float) -> dict[str, Any]:
    return {
        "elapsed_s": round(elapsed_s, 1),
        "port": port,
        "baud": baud,
        "serial_open": serial_open,
        "nmea_lines": state.get("nmea_rx_count", 0),
        "latest_sentence_types": state.get("latest_sentence_types", []),
        "fix_valid": bool(state.get("fix_valid")),
        "fix_quality": state.get("fix_quality"),
        "rmc_status": state.get("rmc_status"),
        "utc_time": state.get("utc_time"),
        "latitude_deg": state.get("latitude_deg"),
        "longitude_deg": state.get("longitude_deg"),
        "altitude_m": state.get("altitude_m"),
        "num_satellites": state.get("num_satellites") or state.get("satellites_used"),
        "satellites_in_view": state.get("satellites_in_view") or state.get("satellites_visible"),
        "hdop": state.get("hdop"),
        "pdop": state.get("pdop"),
        "vdop": state.get("vdop"),
        "speed_kmh": state.get("speed_kmh"),
        "course_deg": state.get("course_deg"),
        "truth_label": state.get("truth_label", "G60_UNAVAILABLE" if not serial_open else "G60_NO_FIX"),
    }


def _open_first_nmea(port: str | None, baud: int | None, seconds: float):
    if serial is None:
        return None, resolve_g60_port(port), baud or DEFAULT_G60_BAUD, "PYSERIAL_UNAVAILABLE"
    ports = [port] if port else [p for p in candidate_g60_ports(None, include_tty_probe=True) if Path(p).exists()]
    if not ports:
        ports = [resolve_g60_port(port)]
    bauds = [int(baud)] if baud else list(G60_BAUD_CANDIDATES)
    probe_window = min(3.0, max(0.8, seconds / max(1, len(bauds))))
    last_reason = "NO_PORT_OPENED"
    for cand in ports:
        for b in bauds:
            try:
                ser = serial.Serial(cand, b, timeout=0.4, write_timeout=0)
            except Exception as exc:
                last_reason = f"OPEN_FAILED:{cand}:{b}:{exc}"
                continue
            start = time.monotonic(); saw = False
            while time.monotonic() - start < probe_window:
                raw = ser.readline()
                if not raw:
                    continue
                if _is_nmea(raw):
                    saw = True
                    break
            if saw:
                return ser, cand, b, "NMEA_LOCKED"
            try:
                ser.close()
            except Exception:
                pass
            last_reason = f"NO_NMEA_AT:{cand}:{b}"
    return None, ports[0] if ports else resolve_g60_port(port), bauds[0], last_reason


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        rows = []
    fields = list(_state_row({}).keys())
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k) for k in fields})


def main() -> int:
    ap = argparse.ArgumentParser(description="Read-only G60 live fix probe")
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--port", default=None)
    ap.add_argument("--baud", type=int, default=None)
    ap.add_argument("--out-dir", default="reports/g60/live_fix")
    ap.add_argument("--print-raw", action="store_true")
    ap.add_argument("--save-raw", action="store_true")
    ap.add_argument("--require-fix", action="store_true")
    args = ap.parse_args()
    out_dir = ROOT / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    ser, port, baud, reason = _open_first_nmea(args.port, args.baud, args.seconds)
    state = initial_g60_state(); state.update({"port": port, "baud": baud, "mode": "LIVE", "serial_open": bool(ser), "open_reason": reason})
    raw_lines: list[str] = []
    rows: list[dict[str, Any]] = []
    start = time.monotonic(); next_print = start
    print("NO_FIX is a valid indoor GNSS state; it is not treated as risk and coordinates are not fabricated.")
    if ser is None:
        payload = {"status": "WARN", "reason": reason, "state": state, "commands_sent": False, "serial_write_enabled": False}
        (out_dir / "latest_no_fix.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8")
        (out_dir / "latest_nmea.log").write_text(reason + "\n", encoding="utf-8")
        print(json.dumps(_summary_payload(state, port=port, baud=baud, serial_open=False, elapsed_s=0.0), ensure_ascii=False))
        return 2 if args.require_fix else 0
    try:
        while time.monotonic() - start < args.seconds:
            raw = ser.readline()
            if raw:
                text = raw.decode("ascii", errors="ignore").strip()
                raw_lines.append(text)
                if args.print_raw:
                    print(text)
                state = update_g60_state(state, parse_nmea_line(text))
                state.update({"port": port, "baud": baud, "mode": "LIVE", "serial_open": True})
                if state.get("fix_valid"):
                    rows.append(_state_row(state))
            now = time.monotonic()
            if now >= next_print:
                print(json.dumps(_summary_payload(state, port=port, baud=baud, serial_open=True, elapsed_s=now-start), ensure_ascii=False))
                next_print = now + 1.0
    finally:
        ser.close()
    payload = {"status": "PASS" if state.get("fix_valid") else "WARN", "reason": "G60_FIX" if state.get("fix_valid") else "G60_NO_FIX", "state": state, "commands_sent": False, "serial_write_enabled": False, "truthfulness": {"no_fake_lat_lon": True, "no_fix_no_risk": True, "course_display_only": True}}
    (out_dir / "latest_nmea.log").write_text("\n".join(raw_lines) + ("\n" if raw_lines else ""), encoding="utf-8")
    if state.get("fix_valid"):
        (out_dir / "latest_fix.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8")
        _write_csv(out_dir / "latest_fix.csv", rows or [_state_row(state)])
    else:
        (out_dir / "latest_no_fix.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8")
    print(f"g60_live_fix_out_dir={out_dir}")
    print("G60_LIVE_FIX" if state.get("fix_valid") else "G60_LIVE_NO_FIX")
    return 2 if args.require_fix and not state.get("fix_valid") else 0

if __name__ == "__main__":
    raise SystemExit(main())
