#!/usr/bin/env python3
"""Standalone G60 GPS NMEA test with mock support."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.gps.g60_serial import G60GpsSerialReader


def main() -> int:
    parser = argparse.ArgumentParser(description="Test G60 USB GPS/GNSS NMEA parser.")
    parser.add_argument("--port", default="auto")
    parser.add_argument("--baud", default="auto")
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--mock-path", default="data/mock_serial/g60_gps_mock.nmea")
    parser.add_argument("--lidar-port", default="/dev/ttyUSB0")
    parser.add_argument("--output-json", default="reports/g60_gps_test.json")
    parser.add_argument("--output-md", default="reports/g60_gps_test.md")
    args = parser.parse_args()
    reader = G60GpsSerialReader(args.port, args.baud, lidar_port=args.lidar_port, mock=args.mock, mock_path=args.mock_path)
    started = reader.start(); start = time.monotonic(); last = start
    while started and time.monotonic() - start < args.seconds:
        time.sleep(0.05)
        now = time.monotonic()
        if now - last >= 1.0:
            st = reader.get_status(); s = st.last_sample
            print(f"fix={st.fix_valid} lat={getattr(s,'latitude',None)} lon={getattr(s,'longitude',None)} speed={getattr(s,'speed_kmh',None)} course={getattr(s,'course_deg',None)} sats={st.satellites} hdop={getattr(s,'hdop',None)} fps={st.fps:.1f} port={st.port}")
            last = now
    st = reader.get_status(); reader.close()
    result = "PASS_FIX" if st.fix_valid else "GPS_CONNECTED_NO_FIX" if st.samples > 0 else "NO_GPS_DATA"
    payload = {"result": result, "mock": args.mock, "status": st.to_dict()}
    _write(payload, args.output_json, args.output_md)
    print("G60_TEST=" + result)
    return 0


def _write(payload: dict, json_out: str, md_out: str) -> None:
    jp, mp = ROOT / json_out, ROOT / md_out
    jp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    st = payload["status"]; s = st.get("last_sample") or {}
    mp.write_text(f"# G60 GPS USB Test\n\nResult: **{payload['result']}**\n\nMock: {payload['mock']}\n\nPort: `{st.get('port')}`\n\nFix: {st.get('fix_valid')}\n\nLat/Lon: {s.get('latitude')} / {s.get('longitude')}\n\nSpeed: {s.get('speed_kmh')} km/h\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
