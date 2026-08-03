#!/usr/bin/env python3
"""VisionGuard RC10.4 Web Dashboard.

Standard-library http.server only. No control APIs, no alerts, no STM32, and no
voice commands.
"""

from __future__ import annotations

import argparse
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.demo.rc10_demo_state import demo_snapshot
from visionguard.runtime.rc8_async_pipeline import RC8Pipeline
from visionguard.web.rc10_4_server import RC104StateProvider, run_server
from visionguard.web.rc10_state import snapshot_from_pipeline, write_state_json

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
DEFAULT_H30_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"
DEFAULT_G60_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"


def main() -> int:
    args = parse_args()
    provider = RC104StateProvider(demo_snapshot(0.0) if args.mode == "demo" else {})
    stop = threading.Event()
    updater = threading.Thread(target=update_loop, args=(args, provider, stop), daemon=True)
    updater.start()
    try:
        print("RC10_4_WEB_DASHBOARD_START alerts_off=True no_stm32_control=True no_voice_commands=True")
        run_server(args.host, args.port, provider, stop)
    except KeyboardInterrupt:
        print("RC10_4_WEB_STOP_REQUESTED")
    finally:
        stop.set()
        updater.join(timeout=2.0)
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VisionGuard RC10.4 Web Dashboard")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=8014)
    p.add_argument("--mode", choices=("live", "replay", "demo"), default="demo")
    p.add_argument("--state-json", default="reports/rc10_4/latest_state.json")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--front", default="/dev/video0")
    p.add_argument("--left", default="/dev/video2")
    p.add_argument("--right", default="/dev/video4")
    p.add_argument("--lidar-port", default=DEFAULT_LIDAR_PORT)
    p.add_argument("--lidar-baud", type=int, default=230400)
    p.add_argument("--h30-port", default=DEFAULT_H30_PORT)
    p.add_argument("--h30-baud", type=int, default=460800)
    p.add_argument("--g60-port", default=DEFAULT_G60_PORT)
    p.add_argument("--g60-baud", type=int, default=9600)
    p.add_argument("--enable-cameras", action="store_true")
    p.add_argument("--enable-lidar", action="store_true")
    p.add_argument("--enable-h30-ui", action="store_true")
    p.add_argument("--enable-g60-ui", action="store_true")
    p.add_argument("--enable-h30-record", action="store_true")
    p.add_argument("--enable-h30-shadow-risk", action="store_true")
    p.add_argument("--enable-h30-fusion", action="store_true")
    p.add_argument("--enable-g60-record", action="store_true")
    p.add_argument("--enable-g60-shadow-context", action="store_true")
    p.add_argument("--enable-g60-fusion", action="store_true")
    p.add_argument("--h30-warn-deg", type=float, default=25.0)
    p.add_argument("--h30-danger-deg", type=float, default=45.0)
    p.add_argument("--h30-debounce-seconds", type=float, default=0.5)
    p.add_argument("--g60-stale-seconds", type=float, default=3.0)
    p.add_argument("--g60-min-satellites", type=int, default=4)
    p.add_argument("--g60-max-hdop", type=float, default=4.0)
    p.add_argument("--yolo-mode", choices=("off", "real", "mock"), default="off")
    p.add_argument("--yolo-device", choices=("AUTO", "NPU", "CPU"), default="AUTO")
    p.add_argument("--prefer-int8", action="store_true")
    p.add_argument("--yolo-model", default="")
    p.add_argument("--yolo-cameras", default="front")
    p.add_argument("--yolo-every-n", type=int, default=3)
    p.add_argument("--yolo-target-fps", type=float, default=5.0)
    p.add_argument("--class-profile", default="safety")
    p.add_argument("--det-thres", type=float, default=0.35)
    return p.parse_args()


def update_loop(args: argparse.Namespace, provider: RC104StateProvider, stop: threading.Event) -> None:
    if args.mode != "live":
        start = time.monotonic()
        while not stop.is_set():
            state = demo_snapshot(time.monotonic() - start, "fusion_danger_demo")
            state["mode"] = "REPLAY" if args.mode == "replay" else "DEMO"
            provider.update(state)
            write_state_json(provider.get_state(), ROOT / args.state_json)
            time.sleep(0.5)
        return
    pipeline = RC8Pipeline(args)
    start = time.monotonic()
    pipeline.start()
    try:
        while not stop.is_set():
            snap = pipeline.snapshot()
            state = snapshot_from_pipeline(snap, mode="live", elapsed_s=time.monotonic() - start)
            frames = {name: item.get("frame") for name, item in (snap.get("cameras", {}) or {}).items() if item.get("frame") is not None}
            provider.update(state, frames=frames)
            write_state_json(provider.get_state(), ROOT / args.state_json)
            time.sleep(0.5)
    finally:
        pipeline.stop()


if __name__ == "__main__":
    raise SystemExit(main())
