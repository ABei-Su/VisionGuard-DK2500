#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.gnss.g60_nmea import (  # noqa: E402
    DEFAULT_G60_BAUD,
    DEFAULT_G60_PORT,
    G60Fix,
    G60NmeaParser,
    append_nmea_checksum,
    read_g60_lines,
)

LOGGER = logging.getLogger("test_g60_nmea")


def main() -> int:
    parser = argparse.ArgumentParser(description="Independent read-only G60 NMEA0183 parser test.")
    parser.add_argument("--mode", choices=("mock", "real"), default="mock")
    parser.add_argument("--port", default=DEFAULT_G60_PORT)
    parser.add_argument("--baud", type=int, default=DEFAULT_G60_BAUD)
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--raw", action="store_true", help="Print raw NMEA lines, capped to a reasonable number.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", force=True)
    nmea = G60NmeaParser()
    raw_printed = 0
    raw_limit = 40
    start = time.monotonic()
    next_report = start + 1.0
    fix_valid_seen = False
    latest: G60Fix | None = None

    try:
        if args.mode == "mock":
            lines = _mock_lines()
            idx = 0
            while time.monotonic() - start < args.seconds:
                line = lines[idx % len(lines)]
                idx += 1
                latest = nmea.feed_line(line)
                if latest and latest.fix_valid:
                    fix_valid_seen = True
                if args.raw and raw_printed < raw_limit:
                    print(f"RAW {line}")
                    raw_printed += 1
                now = time.monotonic()
                if now >= next_report:
                    _print_report(nmea.fix)
                    next_report += 1.0
                time.sleep(0.1)
        else:
            LOGGER.info("G60 real read-only test port=%s baud=%d seconds=%.1f", args.port, args.baud, args.seconds)
            line_iter = read_g60_lines(args.port, args.baud, timeout=0.5)
            while time.monotonic() - start < args.seconds:
                raw = next(line_iter)
                if not raw:
                    now = time.monotonic()
                    if now >= next_report:
                        _print_report(nmea.fix)
                        next_report += 1.0
                    continue
                text = raw.decode("ascii", errors="ignore").strip()
                if args.raw and text and raw_printed < raw_limit:
                    print(f"RAW {text}")
                    raw_printed += 1
                latest = nmea.feed_line(raw)
                if latest and latest.fix_valid:
                    fix_valid_seen = True
                now = time.monotonic()
                if now >= next_report:
                    _print_report(nmea.fix)
                    next_report += 1.0
    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    except Exception as exc:
        LOGGER.error("G60 NMEA test failed: %s", exc)
        return 1

    _print_report(nmea.fix)
    counts = nmea.fix.raw_sentence_counts
    summary = {
        "bytes_seen": nmea.bytes_seen,
        "lines_seen": nmea.lines_seen,
        "checksum_ok_count": nmea.checksum_ok_count,
        "checksum_fail_count": nmea.checksum_fail_count,
        "gga_count": counts.get("GGA", 0),
        "rmc_count": counts.get("RMC", 0),
        "gsa_count": counts.get("GSA", 0),
        "gsv_count": counts.get("GSV", 0),
        "txt_count": counts.get("TXT", 0),
        "fix_valid_seen": fix_valid_seen,
        "latest_fix_valid": nmea.fix.fix_valid,
        "latest_num_satellites": nmea.fix.num_satellites,
        "latest_satellites_in_view": nmea.fix.satellites_in_view,
        "latest_antenna_status": nmea.fix.antenna_status,
        "rmc_status": nmea.fix.rmc_status,
        "fix_quality": nmea.fix.fix_quality,
    }
    print("SUMMARY " + " ".join(f"{key}={value}" for key, value in summary.items()))
    return 0


def _print_report(fix: G60Fix) -> None:
    counts = fix.raw_sentence_counts
    print(
        "G60 "
        f"fix_valid={fix.fix_valid} fix_quality={fix.fix_quality} rmc_status={fix.rmc_status or 'n/a'} "
        f"lat={_fmt(fix.latitude_deg, 7)} lon={_fmt(fix.longitude_deg, 7)} "
        f"satellites={_na(fix.num_satellites)} satellites_in_view={_na(fix.satellites_in_view)} "
        f"hdop={_fmt(fix.hdop, 2)} antenna_status={fix.antenna_status or 'n/a'} "
        f"sentence_counts={_counts_text(counts)}"
    )


def _mock_lines() -> list[str]:
    return [
        append_nmea_checksum("GNGGA,092750.000,3123.2475,N,12128.3416,E,1,08,0.9,12.3,M,0.0,M,,"),
        append_nmea_checksum("GNRMC,092750.000,A,3123.2475,N,12128.3416,E,1.20,84.4,040626,,,A"),
        append_nmea_checksum("GNVTG,84.4,T,,M,1.20,N,2.22,K,A"),
        append_nmea_checksum("GPGSA,A,3,01,02,03,04,05,06,07,08,,,,,1.8,0.9,1.5"),
        append_nmea_checksum("GPGSV,2,1,08,01,40,083,41,02,17,308,42,03,24,125,43,04,30,250,38"),
        append_nmea_checksum("GNGGA,,,,,,0,00,25.5,,,,,,"),
        append_nmea_checksum("GNRMC,,V,,,,,,,,,,M"),
        append_nmea_checksum("GPTXT,01,01,01,ANTENNA OK"),
    ]


def _counts_text(counts: dict[str, int]) -> str:
    keys = ["GGA", "RMC", "GSA", "GSV", "VTG", "ZDA", "TXT"]
    return ",".join(f"{key}:{counts.get(key, 0)}" for key in keys)


def _fmt(value: float | None, digits: int) -> str:
    return "n/a" if value is None else f"{float(value):.{digits}f}"


def _na(value: object) -> str:
    return "n/a" if value is None else str(value)


if __name__ == "__main__":
    raise SystemExit(main())
