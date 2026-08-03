#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.gnss.g60_nmea import DEFAULT_G60_BAUD, DEFAULT_G60_PORT, G60Fix, G60NmeaParser, read_g60_lines

LOGGER = logging.getLogger("record_g60_gnss_csv")

FIELDS = [
    "timestamp_ns",
    "timestamp_s",
    "fix_valid",
    "fix_quality",
    "rmc_status",
    "latitude_deg",
    "longitude_deg",
    "altitude_m",
    "speed_mps",
    "speed_knots",
    "course_deg",
    "num_satellites",
    "satellites_in_view",
    "hdop",
    "pdop",
    "vdop",
    "antenna_status",
    "checksum_ok_count",
    "checksum_fail_count",
    "gga_count",
    "rmc_count",
    "gsa_count",
    "gsv_count",
    "txt_count",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Record G60 GNSS NMEA fix state to CSV, read-only.")
    parser.add_argument("--port", default=DEFAULT_G60_PORT)
    parser.add_argument("--baud", type=int, default=DEFAULT_G60_BAUD)
    parser.add_argument("--seconds", type=float, default=15.0)
    parser.add_argument("--out", default="")
    parser.add_argument("--raw", action="store_true", help="Print a capped number of raw NMEA sentences while recording.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", force=True)
    out = Path(args.out) if args.out else ROOT / "recordings" / "g60" / f"g60_gnss_{time.strftime('%Y%m%d_%H%M%S')}.csv"
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)

    parser_state = G60NmeaParser()
    samples_written = 0
    fix_valid_samples = 0
    fix_valid_seen = False
    raw_printed = 0
    latest = parser_state.fix
    deadline = time.monotonic() + max(0.0, float(args.seconds))

    LOGGER.info("G60 CSV recorder read_only=True port=%s baud=%d seconds=%.1f output=%s", args.port, args.baud, args.seconds, out)
    try:
        lines = read_g60_lines(args.port, args.baud, timeout=0.5)
        with out.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            while time.monotonic() < deadline:
                raw = next(lines)
                if not raw:
                    continue
                text = raw.decode("ascii", errors="ignore").strip()
                if args.raw and text and raw_printed < 40:
                    print(f"RAW {text}")
                    raw_printed += 1
                fix = parser_state.feed_line(raw)
                if fix is None:
                    continue
                latest = fix
                if latest.fix_valid:
                    fix_valid_samples += 1
                    fix_valid_seen = True
                writer.writerow(_row(latest))
                samples_written += 1
    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    except Exception as exc:
        LOGGER.error("G60 CSV recorder failed: %s", exc)
        return 1

    counts = latest.raw_sentence_counts
    print(
        "SUMMARY "
        f"samples_written={samples_written} "
        f"fix_valid_samples={fix_valid_samples} "
        f"fix_valid_seen={fix_valid_seen} "
        f"latest_fix_valid={latest.fix_valid} "
        f"latest_latitude_deg={_val(latest.latitude_deg)} "
        f"latest_longitude_deg={_val(latest.longitude_deg)} "
        f"latest_num_satellites={_na(latest.num_satellites)} "
        f"latest_satellites_in_view={_na(latest.satellites_in_view)} "
        f"latest_antenna_status={latest.antenna_status or 'n/a'} "
        f"checksum_ok_count={latest.checksum_ok_count} "
        f"checksum_fail_count={latest.checksum_fail_count} "
        f"gga_count={counts.get('GGA', 0)} rmc_count={counts.get('RMC', 0)} gsa_count={counts.get('GSA', 0)} gsv_count={counts.get('GSV', 0)} txt_count={counts.get('TXT', 0)} "
        f"output={out}"
    )
    return 0


def _row(fix: G60Fix) -> dict[str, object]:
    counts = fix.raw_sentence_counts
    return {
        "timestamp_ns": int(time.time() * 1_000_000_000),
        "timestamp_s": f"{time.time():.6f}",
        "fix_valid": fix.fix_valid,
        "fix_quality": fix.fix_quality,
        "rmc_status": fix.rmc_status,
        "latitude_deg": _val(fix.latitude_deg),
        "longitude_deg": _val(fix.longitude_deg),
        "altitude_m": _val(fix.altitude_m),
        "speed_mps": _val(fix.speed_mps),
        "speed_knots": _val(fix.speed_knots),
        "course_deg": _val(fix.course_deg),
        "num_satellites": _na(fix.num_satellites),
        "satellites_in_view": _na(fix.satellites_in_view),
        "hdop": _val(fix.hdop),
        "pdop": _val(fix.pdop),
        "vdop": _val(fix.vdop),
        "antenna_status": fix.antenna_status,
        "checksum_ok_count": fix.checksum_ok_count,
        "checksum_fail_count": fix.checksum_fail_count,
        "gga_count": counts.get("GGA", 0),
        "rmc_count": counts.get("RMC", 0),
        "gsa_count": counts.get("GSA", 0),
        "gsv_count": counts.get("GSV", 0),
        "txt_count": counts.get("TXT", 0),
    }


def _val(value: float | None) -> str:
    return "" if value is None else f"{float(value):.8f}"


def _na(value: object) -> str:
    return "" if value is None else str(value)


if __name__ == "__main__":
    raise SystemExit(main())
