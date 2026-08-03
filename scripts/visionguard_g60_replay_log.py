#!/usr/bin/env python3
"""Replay a real captured G60 outdoor NMEA/CSV log."""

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


def _state_from_csv(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(row)
    state = initial_g60_state(); state.update({"mode": "REPLAY", "replay_source": str(path), "replay_label": "OUTDOOR_LOG", "serial_open": False})
    if rows:
        last = rows[-1]
        def num(k):
            try: return float(last.get(k)) if last.get(k) not in (None, "") else None
            except Exception: return None
        state.update({"truth_label": "G60_FIX", "fix_valid": str(last.get("fix_valid")).lower() in {"true", "1", "yes"}, "latitude_deg": num("latitude_deg"), "longitude_deg": num("longitude_deg"), "lat": num("latitude_deg"), "lon": num("longitude_deg"), "altitude_m": num("altitude_m"), "fix_quality": int(float(last.get("fix_quality") or 0)), "rmc_status": last.get("rmc_status") or "A", "num_satellites": int(float(last.get("num_satellites") or 0)), "satellites_in_view": int(float(last.get("satellites_in_view") or 0)), "hdop": num("hdop"), "pdop": num("pdop"), "vdop": num("vdop"), "speed_kmh": num("speed_kmh"), "speed_mps": num("speed_mps"), "course_deg": num("course_deg"), "distance_m": num("distance_m") or 0.0, "max_speed_kmh": max([float(r.get("speed_kmh") or 0) for r in rows] or [0]), "fix_valid_samples": len(rows), "local_track_xy_m": []})
    return state, rows


def main() -> int:
    ap = argparse.ArgumentParser(description="Replay G60 outdoor log")
    ap.add_argument("log", nargs="?", default="")
    ap.add_argument("--log", dest="log_opt", default="")
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--out-dir", default="reports/g60/replay")
    args = ap.parse_args()
    source_arg = args.log_opt or args.log
    if source_arg:
        source = Path(source_arg)
    else:
        candidates = sorted((ROOT / "reports" / "g60" / "outdoor_logs").glob("session_*/parsed_fix.csv")) + sorted((ROOT / "reports" / "g60" / "outdoor_logs").glob("session_*/raw_nmea.log"))
        source = candidates[-1] if candidates else Path("reports/g60/outdoor_logs/<session>/parsed_fix.csv")
    out_dir = ROOT / args.out_dir; out_dir.mkdir(parents=True, exist_ok=True)
    state = initial_g60_state(); rows: list[dict[str, Any]] = []
    if not source.exists():
        state.update({"mode": "REPLAY", "truth_label": "G60_UNAVAILABLE", "replay_error": f"LOG_NOT_FOUND:{source}"})
    elif source.suffix.lower() == ".csv":
        state, rows = _state_from_csv(source)
    else:
        state.update({"mode": "REPLAY", "replay_source": str(source), "replay_label": "OUTDOOR_LOG", "serial_open": False})
        try:
            for line in source.read_text(encoding="utf-8", errors="ignore").splitlines():
                state = update_g60_state(state, parse_nmea_line(line))
                if state.get("fix_valid"):
                    rows.append(_state_row(state))
        except Exception as exc:
            state["replay_error"] = f"RAW_REPLAY_READ_FAILED:{exc}"
        state.update({"mode": "REPLAY", "replay_source": str(source), "replay_label": "OUTDOOR_LOG", "serial_open": False})
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    payload = {"status": "PASS" if state.get("fix_valid") else "WARN", "mode": "REPLAY", "label": "OUTDOOR_LOG", "not_live_gnss": True, "source": str(source), "state": state, "rows": len(rows), "truthfulness": "REPLAY MODE / OUTDOOR LOG / NOT LIVE GNSS"}
    json_path = out_dir / f"g60_replay_{ts}.json"; md_path = out_dir / f"g60_replay_{ts}.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8")
    md_path.write_text("\n".join(["# G60 Outdoor Log Replay", "", "- mode: `REPLAY MODE`", "- label: `OUTDOOR LOG`", "- live_gnss: `False`", f"- source: `{source}`", f"- fix_valid: `{state.get('fix_valid')}`", f"- samples: `{len(rows) or state.get('fix_valid_samples', 0)}`", f"- json: `{json_path}`"]) + "\n", encoding="utf-8")
    print(json.dumps(_summary_payload(state, port="REPLAY", baud=0, serial_open=False, elapsed_s=0.0), ensure_ascii=False))
    print(f"g60_replay_json={json_path}")
    print(f"g60_replay_md={md_path}")
    print("G60_REPLAY_MODE_OUTDOOR_LOG_NOT_LIVE")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
