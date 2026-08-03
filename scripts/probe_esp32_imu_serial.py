#!/usr/bin/env python3
"""Safely probe ESP32-BNO080 serial bridge with PING/INFO handshake."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.imu.esp32_bno080_serial import Esp32Bno080SerialReader, list_serial_candidates, ping_port


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe ESP32-BNO080 serial bridge, excluding the LiDAR port.")
    parser.add_argument("--port", default="auto")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--lidar-port", default="/dev/ttyUSB0")
    parser.add_argument("--output-json", default="reports/imu_serial_probe.json")
    parser.add_argument("--output-md", default="reports/imu_serial_probe.md")
    args = parser.parse_args()

    candidates = [c.to_dict() for c in list_serial_candidates(args.lidar_port)]
    pings = []
    if args.port == "auto":
        for c in candidates:
            lines = ping_port(c["device"], args.baud)
            pings.append({"device": c["device"], "response": lines})
    reader = Esp32Bno080SerialReader(args.port, args.baud, lidar_port=args.lidar_port)
    started = reader.start()
    start_s = time.monotonic()
    while started and time.monotonic() - start_s < args.seconds:
        time.sleep(0.1)
    status = reader.get_status()
    reader.close()
    result = "PASS" if status.connected and status.last_sample and status.last_sample.status == "OK" else "ESP32_NOT_FOUND" if not started else status.error or "NO_ORIENTATION_DATA"
    payload = {
        "result": result,
        "connected": status.connected,
        "port": status.port,
        "baud": status.baud,
        "samples": status.samples,
        "fps": status.fps,
        "imu_addr": status.imu_addr,
        "firmware_info": status.firmware_info,
        "last_sample": status.last_sample.to_dict() if status.last_sample else None,
        "candidates": candidates,
        "pings": pings,
    }
    _write_reports(payload, args.output_json, args.output_md)
    print("IMU_SERIAL_PROBE=" + result)
    print("IMU_PORT=" + str(payload["port"]))
    print("IMU_SAMPLES=" + str(payload["samples"]))
    return 0


def _write_reports(payload: dict, json_out: str, md_out: str) -> None:
    json_path = _root(json_out)
    md_path = _root(md_out)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# ESP32 IMU Serial Probe", "", f"Result: **{payload['result']}**", "", f"Port: `{payload['port']}`", "", f"Samples: {payload['samples']} FPS: {payload['fps']:.2f}", "", f"IMU addr: `{payload['imu_addr']}`", "", "## Candidates", ""]
    for c in payload["candidates"]:
        lines.append(f"- `{c['device']}` {c.get('description','')} {c.get('hwid','')}")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _root(path: str) -> Path:
    value = Path(path)
    return value if value.is_absolute() else ROOT / value


if __name__ == "__main__":
    raise SystemExit(main())
