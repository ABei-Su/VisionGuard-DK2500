#!/usr/bin/env python3
"""Export all RC12 product console pages as PNG screenshots."""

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
from visionguard.ui.rc12_product_pages import PAGES, render_product_page
from visionguard.ui.rc12_theme import theme
from visionguard.web.rc10_state import snapshot_from_pipeline
from visionguard.web.rc12_state import enrich_state


def main() -> int:
    args = parse_args()
    if cv2 is None or np is None:
        print("RC12_SHOWCASE_FAIL reason=cv2_or_numpy_unavailable")
        return 1
    out_dir = resolve(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    colors = theme(args.theme)
    state = get_state(args)
    pages = []
    for page in PAGES:
        state["page"] = page
        canvas = np.zeros((args.window_height, args.window_width, 3), dtype=np.uint8)
        render_product_page(canvas, state, page, colors)
        path = out_dir / f"{page}.png"
        if cv2.imwrite(str(path), canvas):
            pages.append(page)
            print(f"RC12_PAGE_SAVED page={page} path={path}")
        else:
            print(f"RC12_PAGE_WARNING page={page} reason=imwrite_failed")
    print(f"RC12_SHOWCASE_DONE pages={','.join(pages)} out_dir={out_dir} demo_mode={state.get('demo_mode')}")
    return 0 if len(pages) == len(PAGES) else 1


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VisionGuard RC12 visual showcase")
    p.add_argument("--mode", choices=("live", "replay", "demo"), default="demo")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--seconds", type=float, default=3.0)
    p.add_argument("--out-dir", default="reports/rc12/product_pages")
    p.add_argument("--window-width", type=int, default=1920)
    p.add_argument("--window-height", type=int, default=1080)
    p.add_argument("--theme", choices=("product", "high-contrast"), default="product")
    add_runtime_args(p)
    return p.parse_args()


def add_runtime_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--front", default="/dev/video0")
    p.add_argument("--left", default="/dev/video2")
    p.add_argument("--right", default="/dev/video4")
    p.add_argument("--lidar-port", default="/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0")
    p.add_argument("--lidar-baud", type=int, default=230400)
    p.add_argument("--h30-port", default="/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00")
    p.add_argument("--h30-baud", type=int, default=460800)
    p.add_argument("--g60-port", default="/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00")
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


def resolve(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else ROOT / p


def get_state(args: argparse.Namespace) -> Dict[str, Any]:
    if args.mode != "live":
        state = demo_snapshot(2.5, "fusion_danger_demo")
        state["mode"] = "REPLAY" if args.mode == "replay" else "DEMO"
        return enrich_state(state)
    pipeline = RC8Pipeline(args)
    start = time.monotonic()
    try:
        pipeline.start()
        snap = {}
        while time.monotonic() - start < max(0.5, args.seconds):
            snap = pipeline.snapshot()
            time.sleep(0.1)
        state = snapshot_from_pipeline(snap, mode="live", elapsed_s=time.monotonic() - start, page="overview")
        state["_frames"] = {k: v.get("frame") for k, v in (snap.get("cameras", {}) or {}).items() if v.get("frame") is not None}
        return enrich_state(state)
    except Exception as exc:
        state = demo_snapshot(2.5, "fusion_danger_demo")
        state["mode"] = "DEMO_FALLBACK"
        state["known_limits"].append(f"Live showcase fallback: {exc}")
        return enrich_state(state)
    finally:
        try:
            pipeline.stop()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
