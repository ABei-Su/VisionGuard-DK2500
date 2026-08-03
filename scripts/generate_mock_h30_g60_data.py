#!/usr/bin/env python3
"""Generate mock H30 MINI IMU JSONL and G60 GPS NMEA data for RC4 tests."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate mock H30/G60 serial data for RC4.")
    parser.add_argument("--output-dir", default="data/mock_serial")
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--imu-hz", type=float, default=20.0)
    parser.add_argument("--gps-hz", type=float, default=5.0)
    args = parser.parse_args()
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    imu_path = out / "h30mini_mock.jsonl"
    gps_path = out / "g60_gps_mock.nmea"
    imu_rows = []
    imu_count = max(1, int(args.seconds * args.imu_hz))
    for i in range(imu_count):
        t = i / args.imu_hz
        row = {
            "seq": i,
            "yaw_deg": 25.0 + 8.0 * math.sin(t * 0.5),
            "pitch_deg": 1.5 * math.sin(t * 0.9),
            "roll_deg": 4.0 * math.sin(t * 0.7),
            "ax": 0.04 * math.sin(t),
            "ay": 0.02 * math.cos(t),
            "az": 9.81,
            "gx": 0.2 * math.sin(t * 1.2),
            "gy": 0.1 * math.cos(t * 1.3),
            "gz": 6.0 * math.sin(t * 0.4),
            "mx": 12.0,
            "my": -4.0,
            "mz": 38.0,
            "status": "OK",
        }
        imu_rows.append(json.dumps(row, ensure_ascii=False))
    imu_path.write_text("\n".join(imu_rows) + "\n", encoding="utf-8")
    gps_rows = []
    gps_count = max(1, int(args.seconds * args.gps_hz))
    for i in range(gps_count):
        lat = 31.385390 + i * 0.000002
        lon = 121.476130 + i * 0.000003
        lat_nmea, lat_hemi = _coord_to_nmea(lat, True)
        lon_nmea, lon_hemi = _coord_to_nmea(lon, False)
        hhmmss = f"0359{i % 60:02d}.00"
        speed_knots = 6.2
        course = 82.0
        gps_rows.append(_nmea(f"GNGGA,{hhmmss},{lat_nmea},{lat_hemi},{lon_nmea},{lon_hemi},1,12,0.8,12.4,M,0.0,M,,"))
        gps_rows.append(_nmea(f"GNRMC,{hhmmss},A,{lat_nmea},{lat_hemi},{lon_nmea},{lon_hemi},{speed_knots:.1f},{course:.1f},020626,,,A"))
        gps_rows.append(_nmea(f"GNVTG,{course:.1f},T,,M,{speed_knots:.1f},N,{speed_knots*1.852:.1f},K,A"))
    gps_path.write_text("\n".join(gps_rows) + "\n", encoding="utf-8")
    print(f"MOCK_H30={imu_path}")
    print(f"MOCK_G60={gps_path}")
    return 0


def _coord_to_nmea(value: float, is_lat: bool) -> tuple[str, str]:
    hemi = "N" if is_lat and value >= 0 else "S" if is_lat else "E" if value >= 0 else "W"
    value = abs(value)
    deg = int(value)
    minutes = (value - deg) * 60.0
    width = 2 if is_lat else 3
    return f"{deg:0{width}d}{minutes:07.4f}", hemi


def _nmea(body: str) -> str:
    checksum = 0
    for ch in body:
        checksum ^= ord(ch)
    return f"${body}*{checksum:02X}"


if __name__ == "__main__":
    raise SystemExit(main())
