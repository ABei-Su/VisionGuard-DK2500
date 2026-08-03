#!/usr/bin/env python3
"""Probe H30 MINI USB IMU with multi-protocol read-only parsing and raw capture."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.imu_usb.h30mini_serial import DEFAULT_BAUDS, H30MiniSerialReader, read_serial_sample
from visionguard.imu_usb.h30mini_parser_auto import detect_h30_protocol
from visionguard.usb.serial_device_discovery import LIDAR_VID_PID, discover_serial_devices


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe H30 MINI USB IMU and save raw samples if protocol is unknown.")
    parser.add_argument("--port", default="auto")
    parser.add_argument("--baud", default="auto")
    parser.add_argument("--protocol", choices=("auto", "json", "csv", "wit55", "wheeltec_text", "raw"), default="auto")
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--lidar-port", default="/dev/ttyUSB0")
    parser.add_argument("--save-raw", action="store_true", default=True)
    parser.add_argument("--raw-dir", default="data/serial_captures")
    parser.add_argument("--output-json", default="reports/h30mini_usb_probe.json")
    parser.add_argument("--output-md", default="reports/h30mini_usb_probe.md")
    args = parser.parse_args()
    Path(args.raw_dir).mkdir(parents=True, exist_ok=True)
    raw_records = []
    if args.port == "auto":
        candidates = [d for d in discover_serial_devices() if d.vid_pid.lower() != LIDAR_VID_PID]
    else:
        candidates = []
    for dev in candidates[:6]:
        for baud in DEFAULT_BAUDS:
            raw = read_serial_sample(dev.device, baud, seconds=0.8)
            proto = detect_h30_protocol(raw)
            if raw:
                raw_records.append({"device": dev.device, "baud": baud, "protocol_guess": proto, "bytes": len(raw)})
            if proto not in {"unknown", "unknown_protocol", "gps_nmea_not_imu"}:
                args.port, args.baud, args.protocol = dev.device, str(baud), proto
                break
        if args.port != "auto":
            break
    reader = H30MiniSerialReader(args.port, args.baud, args.protocol, lidar_port=args.lidar_port, save_raw=args.save_raw, raw_dir=args.raw_dir)
    started = reader.start()
    start = time.monotonic()
    while started and time.monotonic() - start < args.seconds:
        time.sleep(0.1)
    status = reader.get_status()
    reader.close()
    result = "PASS" if status.last_sample and status.last_sample.status == "OK" else "UNKNOWN_PROTOCOL" if started else status.error or "H30_NOT_FOUND"
    payload = {"result": result, "status": status.to_dict(), "raw_records": raw_records, "hardware_verified": result == "PASS"}
    _write(payload, args.output_json, args.output_md)
    print("H30_PROBE=" + result)
    print("H30_PORT=" + str(status.port))
    print("H30_PROTOCOL=" + str(status.protocol))
    print("H30_SAMPLES=" + str(status.samples))
    return 0


def _write(payload: dict, json_out: str, md_out: str) -> None:
    jp, mp = ROOT / json_out, ROOT / md_out
    jp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    st = payload["status"]
    sample = st.get("last_sample") or {}
    lines = ["# H30 MINI USB IMU Probe", "", f"Result: **{payload['result']}**", "", "Hardware verified only if real yaw/pitch/roll samples are parsed.", "", f"Port: `{st.get('port')}`", f"Baud: `{st.get('baud')}`", f"Protocol: `{st.get('protocol')}`", f"Samples: {st.get('samples')} FPS: {st.get('fps')}", f"Yaw/Pitch/Roll: {sample.get('yaw_deg')} / {sample.get('pitch_deg')} / {sample.get('roll_deg')}"]
    mp.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
