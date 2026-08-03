#!/usr/bin/env python3
"""VisionGuard RC10 Product Console.

Product-style local UI. This script consumes RC8 pipeline snapshots but does
not modify fusion algorithms, sensor drivers, alerts, or model files.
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
from visionguard.ui.rc10_product_pages import PAGES, render_product_page
from visionguard.ui.rc10_theme import theme
from visionguard.web.rc10_state import snapshot_from_pipeline, write_state_json

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
DEFAULT_H30_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"
DEFAULT_G60_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"
WINDOW_NAME = "VisionGuard RC10 Product Console"


def main() -> int:
    args = _parse_args()
    colors = theme(args.theme)
    show = _show_window(args)
    if args.mode == "demo":
        return _run_demo(args, colors, show)
    if args.mode == "replay":
        return _run_demo(args, colors, show, replay=True)
    return _run_live(args, colors, show)


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VisionGuard RC10 Product Console")
    p.add_argument("--mode", choices=("live", "replay", "demo"), default="live")
    p.add_argument("--page", choices=PAGES, default="overview")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--seconds", type=float, default=0.0)
    p.add_argument("--window-width", type=int, default=1920)
    p.add_argument("--window-height", type=int, default=1080)
    p.add_argument("--display-scale", type=float, default=1.0)
    p.add_argument("--fullscreen", action="store_true")
    p.add_argument("--theme", choices=("product", "high-contrast"), default="product")
    p.add_argument("--target-ui-fps", type=float, default=20.0)
    p.add_argument("--save-screenshots-dir", default="")
    p.add_argument("--screenshot-every-sec", type=float, default=0.0)
    p.add_argument("--web-state-out", default="reports/rc10/latest_state.json")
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
    p.add_argument("--enable-h30-record", action="store_true")
    p.add_argument("--enable-h30-shadow-risk", action="store_true")
    p.add_argument("--enable-h30-fusion", action="store_true")
    p.add_argument("--enable-g60-ui", action="store_true")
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
    p.add_argument("--record-csv", action="store_true")
    return p.parse_args()


def _run_live(args: argparse.Namespace, colors: Dict[str, tuple[int, int, int]], show: bool) -> int:
    pipeline = RC8Pipeline(args)
    shots = ScreenshotWriter(args, colors)
    print(
        "RC10_PRODUCT_CONSOLE_START mode=LIVE "
        "ALERTS_OFF=True STM32_CONNECTED=False G60_NO_FIX_NO_RISK=True H30_YAW_DISPLAY_ONLY=True G60_COURSE_DISPLAY_ONLY=True"
    )
    start = time.monotonic()
    last_print = -1
    pipeline.start()
    try:
        while True:
            now = time.monotonic()
            elapsed = now - start
            if args.seconds > 0 and elapsed >= args.seconds:
                break
            snap = pipeline.snapshot()
            state = snapshot_from_pipeline(snap, mode="live", elapsed_s=elapsed, page=args.page)
            write_state_json(state, ROOT / args.web_state_out)
            state["_frames"] = _frames_from_snap(snap)
            sec = int(elapsed)
            if sec != last_print:
                last_print = sec
                print(_summary(state))
            shots.maybe_save(state, args.page, elapsed)
            if show:
                canvas = render_canvas(args, state, colors)
                cv2.imshow(WINDOW_NAME, _scale(canvas, args.display_scale))
                if args.fullscreen:
                    cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    break
            time.sleep(max(0.01, 1.0 / max(1.0, args.target_ui_fps)))
    finally:
        pipeline.stop()
        shots.summary()
        if show:
            cv2.destroyAllWindows()
    print("RC10_PRODUCT_CONSOLE_DONE main_flow_ok=True alerts_off=True")
    return 0


def _run_demo(args: argparse.Namespace, colors: Dict[str, tuple[int, int, int]], show: bool, replay: bool = False) -> int:
    shots = ScreenshotWriter(args, colors)
    start = time.monotonic()
    while True:
        elapsed = time.monotonic() - start
        if args.seconds > 0 and elapsed >= args.seconds:
            break
        state = demo_snapshot(elapsed, "fusion_danger_demo")
        state["mode"] = "REPLAY" if replay else "DEMO"
        state["page"] = args.page
        write_state_json(state, ROOT / args.web_state_out)
        print(_summary(state))
        shots.maybe_save(state, args.page, elapsed)
        if show:
            canvas = render_canvas(args, state, colors)
            cv2.imshow(WINDOW_NAME, _scale(canvas, args.display_scale))
            if (cv2.waitKey(1) & 0xFF) in (ord("q"), ord("Q"), 27):
                break
        time.sleep(1.0)
    shots.summary()
    print("RC10_PRODUCT_CONSOLE_DONE main_flow_ok=True demo_or_replay=True alerts_off=True")
    return 0


def render_canvas(args: argparse.Namespace, state: Dict[str, Any], colors: Dict[str, tuple[int, int, int]]) -> Any:
    if cv2 is None or np is None:
        raise RuntimeError("cv2_or_numpy_unavailable")
    canvas = np.zeros((args.window_height, args.window_width, 3), dtype=np.uint8)
    render_product_page(canvas, state, args.page, colors)
    return canvas


class ScreenshotWriter:
    def __init__(self, args: argparse.Namespace, colors: Dict[str, tuple[int, int, int]]) -> None:
        self.args = args
        self.colors = colors
        self.enabled = bool(args.save_screenshots_dir)
        self.dir = ROOT / args.save_screenshots_dir if args.save_screenshots_dir and not Path(args.save_screenshots_dir).is_absolute() else Path(args.save_screenshots_dir)
        self.interval = float(args.screenshot_every_sec or 0.0)
        self.last = None
        self.saved = 0
        if self.enabled:
            self.dir.mkdir(parents=True, exist_ok=True)

    def maybe_save(self, state: Dict[str, Any], page: str, elapsed: float) -> None:
        if not self.enabled or cv2 is None:
            return
        if self.last is not None and self.interval > 0 and elapsed - self.last < self.interval:
            return
        if self.last is not None and self.interval <= 0:
            return
        path = self.dir / f"rc10_{str(state.get('mode','live')).lower()}_{page}_{self.saved + 1:06d}_{int(elapsed * 1000):06d}.png"
        canvas = render_canvas(self.args, state, self.colors)
        if cv2.imwrite(str(path), canvas):
            self.saved += 1
            self.last = elapsed
            print(f"RC10_SCREENSHOT_SAVED path={path}")
        else:
            print(f"RC10_SCREENSHOT_WARNING path={path} reason=imwrite_failed")

    def summary(self) -> None:
        if self.enabled:
            print(f"RC10_SCREENSHOT_SUMMARY saved={self.saved} dir={self.dir}")


def _frames_from_snap(snap: Dict[str, Any]) -> Dict[str, Any]:
    out = {}
    for name, item in (snap.get("cameras", {}) or {}).items():
        if item.get("frame") is not None:
            out[name] = item.get("frame")
    return out


def _summary(state: Dict[str, Any]) -> str:
    cams = state.get("cameras", {})
    return (
        "RC10_PRODUCT_STATUS "
        f"mode={state.get('mode')} final={state.get('final_risk', {}).get('status')} "
        f"lidar_packets={state.get('lidar', {}).get('packets', 0)} "
        f"h30_status={state.get('h30', {}).get('status')} g60_status={state.get('g60', {}).get('status')} "
        f"yolo_device={state.get('yolo', {}).get('device')} yolo_real={state.get('yolo', {}).get('real_available')} "
        f"camera_fps_front={cams.get('front_main', {}).get('fps')} alerts_off=True"
    )


def _show_window(args: argparse.Namespace) -> bool:
    if args.headless or cv2 is None or np is None:
        return False
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        print("NO_DISPLAY_FALLBACK_HEADLESS")
        return False
    return True


def _scale(canvas: Any, scale: float) -> Any:
    if scale == 1.0:
        return canvas
    return cv2.resize(canvas, (max(1, int(canvas.shape[1] * scale)), max(1, int(canvas.shape[0] * scale))))


if __name__ == "__main__":
    raise SystemExit(main())

