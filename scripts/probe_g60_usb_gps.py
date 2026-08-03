#!/usr/bin/env python3
"""Probe G60 USB GPS/GNSS module using read-only NMEA detection."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.gps.g60_serial import DEFAULT_BAUDS, G60GpsSerialReader, read_serial_sample
from visionguard.gps.nmea_parser import has_nmea
from visionguard.usb.serial_device_discovery import LIDAR_VID_PID, discover_serial_devices


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe G60 GPS USB serial NMEA output.")
    parser.add_argument("--port", default="auto")
    parser.add_argument("--baud", default="auto")
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--save-raw", action="store_true", default=True)
    parser.add_argument("--raw-dir", default="data/serial_captures")
    parser.add_argument("--lidar-port", default="/dev/ttyUSB0")
    parser.add_argument("--output-json", default="reports/g60_gps_probe.json")
    parser.add_argument("--output-md", default="reports/g60_gps_probe.md")
    args = parser.parse_args()
    Path(args.raw_dir).mkdir(parents=True, exist_ok=True)
    if args.port == "auto":
        for dev in [d for d in discover_serial_devices() if d.vid_pid.lower() != LIDAR_VID_PID]:
            for baud in DEFAULT_BAUDS:
                raw = read_serial_sample(dev.device, baud, seconds=0.8)
                if has_nmea(raw):
                    args.port, args.baud = dev.device, str(baud)
                    break
            if args.port != "auto":
                break
    reader = G60GpsSerialReader(args.port, args.baud, lidar_port=args.lidar_port, save_raw=args.save_raw, raw_dir=args.raw_dir)
    started = reader.start()
    start = time.monotonic()
    while started and time.monotonic() - start < args.seconds:
        time.sleep(0.1)
    status = reader.get_status(); reader.close()
    if status.fix_valid:
        result = "PASS_FIX"
    elif status.samples > 0:
        result = "GPS_CONNECTED_NO_FIX"
    else:
        result = status.error or "NO_GPS_DATA"
    payload = {"result": result, "status": status.to_dict(), "hardware_verified": status.samples > 0}
    _write(payload, args.output_json, args.output_md)
    print("G60_PROBE=" + result)
    print("G60_PORT=" + str(status.port))
    print("G60_SAMPLES=" + str(status.samples))
    return 0


def _write(payload: dict, json_out: str, md_out: str) -> None:
    jp, mp = ROOT / json_out, ROOT / md_out
    jp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    st = payload["status"]; s = st.get("last_sample") or {}
    mp.write_text(f"# G60 GPS USB Probe\n\nResult: **{payload['result']}**\n\nPort: `{st.get('port')}`\n\nBaud: `{st.get('baud')}`\n\nProtocol: `{st.get('protocol')}`\n\nFix: {st.get('fix_valid')} satellites={st.get('satellites')}\n\nLat/Lon: {s.get('latitude')} / {s.get('longitude')}\n\nSpeed/Course: {s.get('speed_kmh')} km/h / {s.get('course_deg')} deg\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
