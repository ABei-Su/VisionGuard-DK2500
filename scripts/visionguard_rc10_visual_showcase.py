#!/usr/bin/env python3
"""Generate RC10.1 product console page screenshots.

The showcase is a visual export tool. It does not change fusion, sensors,
alerts, or model files. If live state is unavailable it can fall back to demo
state with truthfulness flags preserved.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore
    np = None  # type: ignore

from visionguard.demo.rc10_demo_state import demo_snapshot
from visionguard.runtime.rc8_async_pipeline import RC8Pipeline
from visionguard.ui.rc10_product_pages import PAGES, render_product_page
from visionguard.ui.rc10_theme import theme
from visionguard.web.rc10_state import snapshot_from_pipeline

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
DEFAULT_H30_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"
DEFAULT_G60_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"


def main() -> int:
    args = parse_args()
    if cv2 is None or np is None:
        print("RC10_1_SHOWCASE_FAIL reason=cv2_or_numpy_unavailable")
        return 1
    out_dir = ROOT / args.out_dir if not Path(args.out_dir).is_absolute() else Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    colors = theme(args.theme)
    state = build_state(args)
    generated = []
    for page in PAGES:
        state["page"] = page
        canvas = np.zeros((args.window_height, args.window_width, 3), dtype=np.uint8)
        render_product_page(canvas, state, page, colors)
        path = out_dir / f"{page}.png"
        if cv2.imwrite(str(path), canvas):
            generated.append(page)
            print(f"RC10_1_PAGE_SAVED page={page} path={path}")
        else:
            print(f"RC10_1_PAGE_WARNING page={page} reason=imwrite_failed")
    print(
        "RC10_1_SHOWCASE_DONE "
        f"mode={state.get('mode')} pages={','.join(generated)} out_dir={out_dir} "
        f"demo_mode={state.get('demo_mode')} not_real_world_validation={state.get('truthfulness', {}).get('not_real_world_validation')}"
    )
    return 0 if len(generated) == len(PAGES) else 1


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VisionGuard RC10.1 visual showcase generator")
    p.add_argument("--mode", choices=("live", "replay", "demo"), default="demo")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--seconds", type=float, default=3.0)
    p.add_argument("--out-dir", default="reports/rc10_1/product_pages")
    p.add_argument("--window-width", type=int, default=1920)
    p.add_argument("--window-height", type=int, default=1080)
    p.add_argument("--theme", choices=("product", "high-contrast"), default="product")
    p.add_argument("--front", default="/dev/video0")
    p.add_argument("--left", default="/dev/video2")
    p.add_argument("--right", default="/dev/video4")
    p.add_argument("--lidar-port", default=DEFAULT_LIDAR_PORT)
    p.add_argument("--lidar-baud", type=int, default=230400)
    p.add_argument("--h30-port", default=DEFAULT_H30_PORT)
    p.add_argument("--h30-baud", type=int, default=460800)
    p.add_argument("--g60-port", default=DEFAULT_G60_PORT)
    p.add_argument("--g60-baud", type=int, default=9600)
    p.add_argument("--enable-cameras", action="store_true", default=True)
    p.add_argument("--enable-lidar", action="store_true", default=True)
    p.add_argument("--enable-h30-ui", action="store_true", default=True)
    p.add_argument("--enable-g60-ui", action="store_true", default=True)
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
    p.add_argument("--yolo-mode", choices=("off", "real", "mock"), default="real")
    p.add_argument("--yolo-device", choices=("AUTO", "NPU", "CPU"), default="AUTO")
    p.add_argument("--prefer-int8", action="store_true", default=True)
    p.add_argument("--yolo-model", default="")
    p.add_argument("--yolo-cameras", default="front")
    p.add_argument("--yolo-every-n", type=int, default=3)
    p.add_argument("--yolo-target-fps", type=float, default=5.0)
    p.add_argument("--class-profile", default="safety")
    p.add_argument("--det-thres", type=float, default=0.35)
    return p.parse_args()


def build_state(args: argparse.Namespace) -> Dict[str, Any]:
    if args.mode == "demo":
        return demo_snapshot(2.5, "fusion_danger_demo")
    try:
        pipeline = RC8Pipeline(args)
        pipeline.start()
        start = time.monotonic()
        snap = {}
        while time.monotonic() - start < max(0.5, args.seconds):
            snap = pipeline.snapshot()
            time.sleep(0.1)
        pipeline.stop()
        state = snapshot_from_pipeline(snap, mode=args.mode, elapsed_s=time.monotonic() - start, page="overview")
        state["_frames"] = {name: item.get("frame") for name, item in (snap.get("cameras", {}) or {}).items() if item.get("frame") is not None}
        return state
    except Exception as exc:
        state = demo_snapshot(2.5, "fusion_danger_demo")
        state["mode"] = "DEMO_FALLBACK"
        state["truthfulness"]["not_real_world_validation"] = True
        state["known_limits"].append(f"Live showcase fallback: {exc}")
        return state


if __name__ == "__main__":
    raise SystemExit(main())
