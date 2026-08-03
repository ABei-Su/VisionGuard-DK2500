#!/usr/bin/env python3
"""Read ESP32-BNO080 IMU data and report PASS/PARTIAL/FAIL without touching LiDAR."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.imu.esp32_bno080_serial import Esp32Bno080SerialReader


def main() -> int:
    parser = argparse.ArgumentParser(description="Test ESP32-BNO080 IMU serial bridge.")
    parser.add_argument("--port", default="auto")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--zero", action="store_true")
    parser.add_argument("--show-raw", action="store_true")
    parser.add_argument("--lidar-port", default="/dev/ttyUSB0")
    parser.add_argument("--output-json", default="reports/esp32_bno080_imu_test.json")
    parser.add_argument("--output-md", default="reports/esp32_bno080_imu_test.md")
    args = parser.parse_args()
    reader = Esp32Bno080SerialReader(args.port, args.baud, lidar_port=args.lidar_port)
    started = reader.start()
    if args.zero and started:
        reader.zero()
    start = time.monotonic()
    last_print = start
    while started and time.monotonic() - start < args.seconds:
        time.sleep(0.05)
        now = time.monotonic()
        if now - last_print >= 1.0:
            status = reader.get_status()
            sample = status.last_sample
            print(_line(status, sample))
            if args.show_raw:
                for raw in reader.raw_lines[-3:]:
                    print("RAW " + raw)
            last_print = now
    status = reader.get_status()
    reader.close()
    sample = status.last_sample
    if not started:
        result = "FAIL:ESP32_NOT_FOUND"
    elif status.error == "BNO080_NOT_FOUND" or (sample and sample.status == "BNO080_NOT_FOUND"):
        result = "FAIL:BNO080_NOT_FOUND"
    elif sample and sample.status == "OK" and sample.yaw_deg is not None:
        result = "PASS"
    elif sample and "FOUND" in sample.status:
        result = "PARTIAL:BNO080_FOUND_NO_ORIENTATION_DATA"
    else:
        result = "FAIL:NO_IMU_DATA"
    payload = {"result": result, "status": status.to_dict(), "last_sample": sample.to_dict() if sample else None}
    _write(payload, args.output_json, args.output_md)
    print("IMU_TEST=" + result)
    return 0


def _line(status, sample) -> str:
    if sample is None:
        return f"fps={status.fps:.1f} status={status.error or 'NO_SAMPLE'} port={status.port}"
    return (
        f"fps={status.fps:.1f} yaw={sample.yaw_deg} pitch={sample.pitch_deg} roll={sample.roll_deg} "
        f"ax={sample.ax_mps2} ay={sample.ay_mps2} az={sample.az_mps2} status={sample.status} port={status.port}"
    )


def _write(payload: dict, json_out: str, md_out: str) -> None:
    json_path = _root(json_out)
    md_path = _root(md_out)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    sample = payload.get("last_sample") or {}
    lines = ["# ESP32 BNO080 IMU Test", "", f"Result: **{payload['result']}**", "", f"Port: `{payload['status']['port']}`", "", f"FPS: {payload['status']['fps']:.2f}", "", f"Yaw/Pitch/Roll: {sample.get('yaw_deg')} / {sample.get('pitch_deg')} / {sample.get('roll_deg')}"]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _root(path: str) -> Path:
    value = Path(path)
    return value if value.is_absolute() else ROOT / value


if __name__ == "__main__":
    raise SystemExit(main())
