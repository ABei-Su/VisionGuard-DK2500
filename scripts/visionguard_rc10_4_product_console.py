#!/usr/bin/env python3
"""VisionGuard RC10.4 Product Console.

Display/export wrapper for RC10.4. It does not change fusion, sensor drivers,
YOLO loading, alerts, STM32, or voice command behavior.
"""

from __future__ import annotations

import argparse
import os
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
from visionguard.ui.rc10_4_product_pages import PAGES, render_product_page
from visionguard.ui.rc10_4_theme import theme
from visionguard.web.rc10_state import snapshot_from_pipeline, write_state_json

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
DEFAULT_H30_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"
DEFAULT_G60_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"


def main() -> int:
    args = parse_args()
    if cv2 is None or np is None:
        print("RC10_4_PRODUCT_CONSOLE_FAIL reason=cv2_or_numpy_unavailable")
        return 1
    colors = theme(args.theme)
    show = should_show(args)
    state = demo_snapshot(0.0, "fusion_danger_demo")
    pipeline = None
    start = time.monotonic()
    saved = 0
    last_save = -999.0
    if args.mode == "live":
        pipeline = RC8Pipeline(args)
        pipeline.start()
    try:
        while True:
            elapsed = time.monotonic() - start
            if args.seconds > 0 and elapsed >= args.seconds:
                break
            if pipeline is not None:
                snap = pipeline.snapshot()
                state = snapshot_from_pipeline(snap, mode="live", elapsed_s=elapsed, page=args.page)
                state["_frames"] = {k: v.get("frame") for k, v in (snap.get("cameras", {}) or {}).items() if v.get("frame") is not None}
            else:
                state = demo_snapshot(elapsed, "fusion_danger_demo")
                state["mode"] = "REPLAY" if args.mode == "replay" else "DEMO"
            state["page"] = args.page
            write_state_json(state, ROOT / args.web_state_out)
            if args.save_screenshots_dir and (saved == 0 or elapsed - last_save >= max(0.1, args.screenshot_every_sec)):
                saved += save_page(args, colors, state, args.page, saved + 1, elapsed)
                last_save = elapsed
            if show:
                canvas = make_canvas(args, state, colors, args.page)
                cv2.imshow("VisionGuard RC10.4 Product Console", scale(canvas, args.display_scale))
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    break
                if key in KEY_TO_PAGE:
                    args.page = KEY_TO_PAGE[key]
                elif key in (ord("n"), 9):
                    args.page = next_page(args.page, 1)
                elif key in (ord("p"),):
                    args.page = next_page(args.page, -1)
                elif key == ord("s"):
                    saved += save_page(args, colors, state, args.page, saved + 1, elapsed)
                elif key == ord("e"):
                    saved += export_all(args, colors, state, elapsed)
            else:
                print(summary(state))
            time.sleep(max(0.02, 1.0 / max(1.0, args.target_ui_fps)))
    finally:
        if pipeline is not None:
            pipeline.stop()
        if show:
            cv2.destroyAllWindows()
    print(f"RC10_4_PRODUCT_CONSOLE_DONE main_flow_ok=True screenshots={saved} alerts_off=True no_stm32_control=True no_voice_commands=True")
    return 0


KEY_TO_PAGE = {
    ord("1"): "overview",
    ord("2"): "cameras",
    ord("3"): "safety",
    ord("4"): "lidar",
    ord("5"): "pose",
    ord("6"): "gnss",
    ord("7"): "yolo",
    ord("8"): "health",
    ord("9"): "recording",
    ord("0"): "demo",
}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VisionGuard RC10.4 Product Console")
    p.add_argument("--mode", choices=("live", "replay", "demo"), default="demo")
    p.add_argument("--page", choices=PAGES, default="overview")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--seconds", type=float, default=3.0)
    p.add_argument("--window-width", type=int, default=1920)
    p.add_argument("--window-height", type=int, default=1080)
    p.add_argument("--display-scale", type=float, default=1.0)
    p.add_argument("--fullscreen", action="store_true")
    p.add_argument("--theme", choices=("product", "high-contrast"), default="product")
    p.add_argument("--target-ui-fps", type=float, default=20.0)
    p.add_argument("--save-screenshots-dir", default="")
    p.add_argument("--screenshot-every-sec", type=float, default=1.0)
    p.add_argument("--web-state-out", default="reports/rc10_4/latest_state.json")
    add_runtime_args(p)
    return p.parse_args()


def add_runtime_args(p: argparse.ArgumentParser) -> None:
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


def should_show(args: argparse.Namespace) -> bool:
    return bool(not args.headless and cv2 is not None and np is not None and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")))


def make_canvas(args: argparse.Namespace, state: Dict[str, Any], colors: Dict[str, tuple[int, int, int]], page: str) -> Any:
    canvas = np.zeros((args.window_height, args.window_width, 3), dtype=np.uint8)
    render_product_page(canvas, state, page, colors)
    return canvas


def save_page(args: argparse.Namespace, colors: Dict[str, tuple[int, int, int]], state: Dict[str, Any], page: str, index: int, elapsed: float) -> int:
    out_dir = ROOT / args.save_screenshots_dir if not Path(args.save_screenshots_dir).is_absolute() else Path(args.save_screenshots_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"rc10_4_{str(state.get('mode','demo')).lower()}_{page}_{index:06d}_{int(elapsed * 1000):06d}.png"
    ok = cv2.imwrite(str(path), make_canvas(args, state, colors, page))
    print(f"RC10_4_SCREENSHOT_{'SAVED' if ok else 'WARNING'} path={path}")
    return 1 if ok else 0


def export_all(args: argparse.Namespace, colors: Dict[str, tuple[int, int, int]], state: Dict[str, Any], elapsed: float) -> int:
    count = 0
    for i, page in enumerate(PAGES, start=1):
        count += save_page(args, colors, state, page, i, elapsed)
    return count


def next_page(page: str, delta: int) -> str:
    idx = PAGES.index(page) if page in PAGES else 0
    return PAGES[(idx + delta) % len(PAGES)]


def scale(canvas: Any, factor: float) -> Any:
    if factor == 1.0:
        return canvas
    return cv2.resize(canvas, (max(1, int(canvas.shape[1] * factor)), max(1, int(canvas.shape[0] * factor))))


def summary(s: Dict[str, Any]) -> str:
    return (
        "RC10_4_PRODUCT_STATUS "
        f"mode={s.get('mode')} page={s.get('page')} final={s.get('final_risk', {}).get('status')} "
        f"lidar={s.get('lidar', {}).get('status')} h30={s.get('h30', {}).get('status')} "
        f"g60={s.get('g60', {}).get('status')} yolo={s.get('yolo', {}).get('device')} "
        "alerts_off=True no_stm32_control=True no_voice_commands=True"
    )


if __name__ == "__main__":
    raise SystemExit(main())
