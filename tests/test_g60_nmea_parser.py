#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.sensors.g60_nmea import (
    empty_g60_state,
    nmea_checksum_ok,
    parse_nmea_line,
    update_from_lines,
    update_g60_state,
)


def ck(body: str) -> str:
    checksum = 0
    for ch in body:
        checksum ^= ord(ch)
    return f"${body}*{checksum:02X}"


def assert_no_real_position(state):
    assert state["fix_valid"] is False, state
    assert state["lat"] is None and state["lon"] is None, state
    assert state["truth_label"] == "G60_NO_FIX", state
    assert state["risk_contribution"] == 0.0, state


def test_gga_fs_zero_no_fix():
    s = update_from_lines([ck("GNGGA,021530.00,,,,,0,00,25.5,,,,,,,")])
    assert_no_real_position(s)
    assert s["fix_quality"] == 0, s
    assert s["satellites_used"] == 0, s
    assert s["hdop"] == 25.5, s


def test_gga_fs_one_fix():
    s = update_from_lines([ck("GPGGA,021531.00,3107.0000,N,12130.0000,E,1,08,0.9,10.0,M,0.0,M,,")])
    assert s["fix_valid"] is True, s
    assert s["fix_source"] == "GGA", s
    assert s["lat"] is not None and s["lon"] is not None, s
    assert s["satellites_used"] == 8, s


def test_rmc_v_no_fix():
    s = update_from_lines([ck("GNRMC,021530.00,V,,,,,,,240626,,,N")])
    assert_no_real_position(s)
    assert s["rmc_status"] == "V", s


def test_rmc_a_fix():
    s = update_from_lines([ck("GPRMC,021531.00,A,3107.0000,N,12130.0000,E,1.0,88.0,240626,,,A")])
    assert s["fix_valid"] is True, s
    assert s["fix_source"] == "RMC", s
    assert s["course_display_only"] is True, s
    assert 0.50 < s["speed_mps"] < 0.53, s
    assert s["course_deg"] == 88.0, s


def test_gsa_fix_types():
    for fix_type in (1, 2, 3):
        s = update_from_lines([ck(f"GNGSA,A,{fix_type},01,02,03,04,05,06,07,08,09,10,11,12,1.1,0.9,0.8")])
        assert s["gsa_fix_type"] == fix_type, s
        assert s["fix_valid"] is False, s
        assert s["lat"] is None and s["lon"] is None, s


def test_gsv_visible_does_not_fix():
    s = update_from_lines([ck("GPGSV,2,1,08,01,40,083,41,02,17,308,38,03,23,120,37,04,15,250,35")])
    assert s["satellites_visible"] == 8, s
    assert_no_real_position(s)


def test_vtg_display_only():
    s = update_from_lines([ck("GNVTG,88.0,T,,M,1.0,N,1.852,K,A")])
    assert s["course_deg"] == 88.0, s
    assert 0.51 < s["speed_mps"] < 0.52, s
    assert s["course_display_only"] is True, s
    assert_no_real_position(s)


def test_txt_antenna_status():
    for raw, expected in [
        ("GPTXT,01,01,02,ANTENNA OK", "ANTENNA OK"),
        ("GNTXT,01,01,02,ANTENNA OPEN", "ANTENNA OPEN"),
        ("GPTXT,01,01,02,ANTENNA SHORT", "ANTENNA SHORT"),
    ]:
        s = update_from_lines([ck(raw)])
        assert s["antenna_status"] == expected, s


def test_bad_checksum_discarded():
    bad = "$GNGGA,021531.00,3107.0000,N,12130.0000,E,1,08,0.9,10.0,M,0.0,M,,*00"
    assert not nmea_checksum_ok(bad)
    p = parse_nmea_line(bad)
    assert p["valid"] is False
    s = update_from_lines([bad])
    assert s["checksum_bad_count"] == 1, s
    assert s["checksum_fail_count"] == 1, s
    assert_no_real_position(s)


def test_short_fields_do_not_crash_or_clear_previous_fix():
    state = empty_g60_state()
    state = update_g60_state(state, parse_nmea_line(ck("GNGGA,021531.00,3107.0000,N,12130.0000,E,1,08,0.9,10.0,M,0.0,M,,")))
    assert state["fix_valid"] is True, state
    lat, lon = state["lat"], state["lon"]
    state = update_g60_state(state, parse_nmea_line(ck("GNGGA,021532.00")))
    assert state["fix_valid"] is True, state
    assert state["lat"] == lat and state["lon"] == lon, state
    assert state["last_error"] == "INCOMPLETE_GGA", state


def test_no_fix_after_valid_clears_lat_lon_when_no_fix_sources_remain():
    lines = [
        ck("GNGGA,021531.00,3107.0000,N,12130.0000,E,1,08,0.9,10.0,M,0.0,M,,"),
        ck("GNGGA,021532.00,,,,,0,00,25.5,,,,,,,"),
        ck("GNRMC,021532.00,V,,,,,,,240626,,,N"),
    ]
    s = update_from_lines(lines)
    assert_no_real_position(s)


if __name__ == "__main__":
    for name, func in sorted(globals().items()):
        if name.startswith("test_") and callable(func):
            func()
    print("G60_NMEA_PARSER_TEST_PASS")
