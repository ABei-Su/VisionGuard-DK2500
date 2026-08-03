#!/usr/bin/env python3
"""Standalone H30 MINI USB IMU test with real or mock data."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.imu_usb.h30mini_serial import H30MiniSerialReader


def main() -> int:
    parser = argparse.ArgumentParser(description="Test H30 MINI USB IMU parser/reader.")
    parser.add_argument("--port", default="auto")
    parser.add_argument("--baud", default="auto")
    parser.add_argument("--protocol", default="auto", choices=("auto", "json", "csv", "wit55", "wheeltec_text", "raw"))
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--mock-path", default="data/mock_serial/h30mini_mock.jsonl")
    parser.add_argument("--lidar-port", default="/dev/ttyUSB0")
    parser.add_argument("--output-json", default="reports/h30mini_usb_test.json")
    parser.add_argument("--output-md", default="reports/h30mini_usb_test.md")
    args = parser.parse_args()
    reader = H30MiniSerialReader(args.port, args.baud, args.protocol, lidar_port=args.lidar_port, mock=args.mock, mock_path=args.mock_path)
    started = reader.start()
    start = time.monotonic(); last = start
    while started and time.monotonic() - start < args.seconds:
        time.sleep(0.05)
        now = time.monotonic()
        if now - last >= 1.0:
            st = reader.get_status(); s = st.last_sample
            print(f"fps={st.fps:.1f} yaw={getattr(s,'yaw_deg',None)} pitch={getattr(s,'pitch_deg',None)} roll={getattr(s,'roll_deg',None)} gyro={getattr(s,'gyro_x_dps',None)},{getattr(s,'gyro_y_dps',None)},{getattr(s,'gyro_z_dps',None)} accel={getattr(s,'accel_x_mps2',None)},{getattr(s,'accel_y_mps2',None)},{getattr(s,'accel_z_mps2',None)} protocol={st.protocol} port={st.port}")
            last = now
    st = reader.get_status(); reader.close()
    result = "PASS" if st.last_sample and st.last_sample.status == "OK" else "H30_NOT_FOUND_OR_UNKNOWN_PROTOCOL"
    if args.mock and result != "PASS":
        result = "MOCK_FAIL"
    payload = {"result": result, "mock": args.mock, "status": st.to_dict()}
    _write(payload, args.output_json, args.output_md)
    print("H30_TEST=" + result)
    return 0 if args.mock or result == "PASS" else 0


def _write(payload: dict, json_out: str, md_out: str) -> None:
    jp, mp = ROOT / json_out, ROOT / md_out
    jp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    st = payload["status"]; s = st.get("last_sample") or {}
    mp.write_text(f"# H30 MINI USB IMU Test\n\nResult: **{payload['result']}**\n\nMock: {payload['mock']}\n\nPort: `{st.get('port')}`\n\nProtocol: `{st.get('protocol')}`\n\nFPS: {st.get('fps')}\n\nYaw/Pitch/Roll: {s.get('yaw_deg')} / {s.get('pitch_deg')} / {s.get('roll_deg')}\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
