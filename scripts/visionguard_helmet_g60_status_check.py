#!/usr/bin/env python3
"""Helmet-mounted G60 GNSS status check.

Indoor NO_FIX is an expected INFO/PASS state and contributes no risk.
"""

from __future__ import annotations

import argparse
import sys
import time
from typing import Any

from helmet_mount_common import G60_DIR, G60_PORT, LOG_DIR, iso_now, ts, write_json, write_log, write_md


def main() -> int:
    args = parse_args()
    stamp = ts()
    G60_DIR.mkdir(parents=True, exist_ok=True)
    parser_state: Any = None
    error = ""
    raw_preview: list[str] = []
    try:
        import serial  # type: ignore
        from visionguard.gnss.g60_nmea import G60NmeaParser

        nmea = G60NmeaParser()
        ser = serial.Serial(args.port, args.baud, timeout=0.25, write_timeout=0)
        start = time.monotonic()
        try:
            while time.monotonic() - start < args.seconds:
                raw = ser.readline()
                if raw:
                    if len(raw_preview) < 20:
                        raw_preview.append(raw.decode("ascii", errors="ignore").strip())
                    fix = nmea.feed_line(raw)
                    if fix is not None:
                        parser_state = fix
        finally:
            ser.close()
        if parser_state is None:
            parser_state = nmea.fix
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    summary = fix_summary(parser_state)
    status, reasons = evaluate(error, summary)
    data = {
        "generated_by": "visionguard_helmet_g60_status_check.py",
        "timestamp": iso_now(),
        "status": status,
        "reasons": reasons,
        "port": args.port,
        "baud": args.baud,
        "seconds": args.seconds,
        "bytes": summary.get("bytes_seen", 0),
        "nmea_sentences": summary.get("lines_seen", 0),
        "fix_valid": summary.get("fix_valid", False),
        "fix_status": "G60_FIX" if summary.get("fix_valid") else "G60_NO_FIX",
        "satellites": summary.get("num_satellites"),
        "satellites_in_view": summary.get("satellites_in_view"),
        "hdop": summary.get("hdop"),
        "lat": summary.get("latitude_deg") if summary.get("fix_valid") else None,
        "lon": summary.get("longitude_deg") if summary.get("fix_valid") else None,
        "course": summary.get("course_deg") if summary.get("fix_valid") else None,
        "antenna_status": summary.get("antenna_status"),
        "sentence_counts": summary.get("raw_sentence_counts", {}),
        "raw_preview": raw_preview,
        "indoor_no_fix_is_ok": True,
        "no_fix_no_risk": True,
        "course_display_only": True,
        "outdoor_first_fix_claimed": False,
    }
    json_path = G60_DIR / f"g60_status_{stamp}.json"
    md_path = G60_DIR / f"g60_status_{stamp}.md"
    log_path = LOG_DIR / f"g60_status_{stamp}.txt"
    write_json(json_path, data)
    write_log(log_path, data)
    write_md(
        md_path,
        "VisionGuard Helmet G60 Status Check",
        data,
        [
            "",
            "## Boundary",
            "",
            "- Indoor `G60_NO_FIX` is expected and is not a risk input.",
            "- Course is display-only.",
            "- This check does not claim outdoor first fix validation.",
        ],
    )
    print(f"HELMET_G60_STATUS_{status}")
    print(f"json={json_path}")
    print(f"md={md_path}")
    print(f"log={log_path}")
    return 0 if status in {"PASS", "WARN"} else 2


def fix_summary(fix: Any) -> dict[str, Any]:
    if fix is None:
        return {}
    if hasattr(fix, "to_dict"):
        return fix.to_dict()
    return {}


def evaluate(error: str, summary: dict[str, Any]) -> tuple[str, list[str]]:
    if error:
        return "FAIL", [error]
    if int(summary.get("bytes_seen") or 0) <= 0 or int(summary.get("lines_seen") or 0) <= 0:
        return "WARN", ["G60_SERIAL_OPENED_BUT_NO_NMEA_DATA"]
    if not summary.get("fix_valid"):
        return "PASS", ["G60_NO_FIX_INDOOR_INFO_NO_RISK"]
    return "PASS", ["G60_FIX_SEEN_DISPLAY_ONLY_NO_OUTDOOR_VALIDATION_CLAIM"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Helmet G60 GNSS status check")
    parser.add_argument("--seconds", type=float, default=20.0)
    parser.add_argument("--port", default=G60_PORT)
    parser.add_argument("--baud", type=int, default=9600)
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(main())
