#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.gnss.g60_nmea import DEFAULT_G60_BAUD, DEFAULT_G60_PORT, G60Fix, G60NmeaParser, read_g60_lines

LOGGER = logging.getLogger("g60_fix_watch")


def main() -> int:
    parser = argparse.ArgumentParser(description="Watch G60 GNSS fix state for open-sky bringup, read-only.")
    parser.add_argument("--port", default=DEFAULT_G60_PORT)
    parser.add_argument("--baud", type=int, default=DEFAULT_G60_BAUD)
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--print-raw-fix", action="store_true", help="Print raw latest fix dict when first fix appears.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", force=True)
    nmea = G60NmeaParser()
    latest = nmea.fix
    start = time.monotonic()
    deadline = start + max(0.0, float(args.seconds))
    next_report = start
    first_fix_printed = False

    LOGGER.info("G60 fix watch read_only=True port=%s baud=%d seconds=%.1f", args.port, args.baud, args.seconds)
    try:
        lines = read_g60_lines(args.port, args.baud, timeout=0.5)
        while time.monotonic() < deadline:
            raw = next(lines)
            if raw:
                fix = nmea.feed_line(raw)
                if fix is not None:
                    latest = fix
                    if fix.fix_valid and not first_fix_printed:
                        first_fix_printed = True
                        elapsed = time.monotonic() - start
                        print(
                            "G60_FIRST_FIX "
                            f"time_to_first_fix_s={elapsed:.1f} "
                            f"latitude_deg={_fmt(fix.latitude_deg, 8)} "
                            f"longitude_deg={_fmt(fix.longitude_deg, 8)} "
                            f"num_satellites={_na(fix.num_satellites)}"
                        )
                        if args.print_raw_fix:
                            print(f"RAW_FIX {fix.to_dict()}")
            now = time.monotonic()
            if now >= next_report:
                _print_report(now - start, latest)
                next_report += 1.0
    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    except Exception as exc:
        LOGGER.error("G60 fix watch failed: %s", exc)
        return 1

    if not first_fix_printed:
        print("G60_NO_FIX suggestion=move_outdoors_open_sky_antenna_up_away_from_metal_wait_cold_start")
    _print_report(time.monotonic() - start, latest)
    counts = latest.raw_sentence_counts
    print(
        "SUMMARY "
        f"latest_fix_valid={latest.fix_valid} "
        f"latest_num_satellites={_na(latest.num_satellites)} "
        f"latest_satellites_in_view={_na(latest.satellites_in_view)} "
        f"latest_antenna_status={latest.antenna_status or 'n/a'} "
        f"rmc_status={latest.rmc_status or 'n/a'} "
        f"fix_quality={latest.fix_quality} "
        f"checksum_ok_count={latest.checksum_ok_count} "
        f"checksum_fail_count={latest.checksum_fail_count} "
        f"gga_count={counts.get('GGA', 0)} rmc_count={counts.get('RMC', 0)} gsa_count={counts.get('GSA', 0)} gsv_count={counts.get('GSV', 0)} txt_count={counts.get('TXT', 0)}"
    )
    return 0


def _print_report(elapsed_s: float, fix: G60Fix) -> None:
    print(
        f"elapsed_s={elapsed_s:.1f} "
        f"fix_valid={fix.fix_valid} "
        f"fix_quality={fix.fix_quality} "
        f"rmc_status={fix.rmc_status or 'n/a'} "
        f"lat={_fmt(fix.latitude_deg, 8)} "
        f"lon={_fmt(fix.longitude_deg, 8)} "
        f"satellites={_na(fix.num_satellites)} "
        f"satellites_in_view={_na(fix.satellites_in_view)} "
        f"hdop={_fmt(fix.hdop, 2)} "
        f"antenna_status={fix.antenna_status or 'n/a'}"
    )


def _fmt(value: float | None, digits: int) -> str:
    return "n/a" if value is None else f"{float(value):.{digits}f}"


def _na(value: object) -> str:
    return "n/a" if value is None else str(value)


if __name__ == "__main__":
    raise SystemExit(main())
