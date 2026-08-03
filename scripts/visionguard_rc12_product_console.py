#!/usr/bin/env python3
"""VisionGuard RC12 Product Console.

Display/export wrapper for RC12. It does not change fusion, sensor drivers,
YOLO loading, Nano/Arduino behavior, or voice command behavior. Intel-side
alerts are software-only unless --arm-alerts is explicitly passed.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time
import json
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
from visionguard.runtime.rc12_device_status import live_device_busy, probe_devices
from visionguard.ui.rc12_product_pages import PAGES, SUPPORTED_PAGES, LEGACY_PAGE_ALIASES, render_product_page
from visionguard.ui.rc12_theme import theme
from visionguard.ui.rc12_font import font_status
from visionguard.ui.rc12_demo_override import presentation_state
from visionguard.alerts.rc12_alert_manager import RC12AlertManager
from visionguard.web.rc10_state import snapshot_from_pipeline, write_state_json
from visionguard.web.rc12_state import enrich_state
from visionguard.sensors.g60_nmea import parse_nmea_line, update_g60_state, initial_g60_state
from helmet_mount_common import apply_camera_binding_to_args, apply_camera_display_transform, helmet_calibration_state, load_helmet_mount_calibration, resolve_camera_display_role

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
DEFAULT_H30_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"
DEFAULT_G60_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"
CAMERA_RENDER_PAGES = {"cameras", "yolo_openvino", "demo"}


def configure_opencv_performance() -> None:
    if cv2 is None:
        return
    try:
        cv2.setUseOptimized(True)
    except Exception:
        pass
    try:
        workers = max(2, min((os.cpu_count() or 4) - 1, 6))
        cv2.setNumThreads(workers)
    except Exception:
        pass


def page_needs_camera_frames(page: str) -> bool:
    return LEGACY_PAGE_ALIASES.get(page, page) in CAMERA_RENDER_PAGES


def main() -> int:
    args = parse_args()
    if cv2 is None or np is None:
        print("RC12_PRODUCT_CONSOLE_FAIL reason=cv2_or_numpy_unavailable")
        return 1
    configure_opencv_performance()
    args.page = LEGACY_PAGE_ALIASES.get(args.page, args.page)
    colors = theme(args.theme)
    show = should_show(args)
    font = font_status()
    if font.get("font_found"):
        print(f"RC12_CN_FONT font_path={font.get('font_path')}")
    else:
        print("CN_FONT_NOT_FOUND fallback ascii")
    helmet_calibration = load_helmet_mount_calibration(args.helmet_calibration)
    apply_camera_binding_to_args(args, helmet_calibration)
    helmet_state = helmet_calibration_state(helmet_calibration)
    print(f"RC12_HELMET_CALIBRATION loaded={helmet_state.get('loaded')} rear_left_flip={helmet_state.get('camera', {}).get('rear_left', {}).get('flip_horizontal')} h30_zero={helmet_state.get('h30', {}).get('zero_calibrated')}")
    presentation = presentation_state()
    alert_manager = RC12AlertManager(armed=bool(getattr(args, "arm_alerts", False)))
    print(f"RC12_ALERTS_MANAGER enabled={alert_manager.enabled} armed={alert_manager.is_armed} hardware_available={alert_manager.hardware_available} no_nano_control={alert_manager.no_nano_control}")
    if presentation.get("demo_override"):
        print("RC12_DEMO_OVERRIDE enabled=True display_only=True real_state_unchanged=True")
    state = demo_snapshot(0.0, "fusion_danger_demo")
    pipeline = None
    mirror_mode = False
    mirror_reason = ""
    device_probe = probe_devices(include_lsof=True)
    start = time.monotonic()
    saved = 0
    last_save = -999.0
    last_state_write = -999.0
    ui_fps = 0.0
    ui_tick_t = time.monotonic()
    ui_tick_count = 0
    ui_loop_ms = 0.0
    if args.mode == "live":
        busy = live_device_busy() if args.device_open_policy == "auto" else {"busy": False, "owners": []}
        if args.device_open_policy == "mirror" or bool(busy.get("busy")):
            mirror_mode = True
            mirror_reason = "live_device_busy_mirror_state" if busy.get("busy") else "manual_mirror_state"
            print(f"RC12_DEVICE_OPEN_POLICY mirror=True reason={mirror_reason} owners={len(busy.get('owners') or [])}")
        else:
            pipeline = RC8Pipeline(args)
            pipeline.start()
    try:
        while True:
            loop_t0 = time.monotonic()
            elapsed = loop_t0 - start
            if args.seconds > 0 and elapsed >= args.seconds:
                break
            if pipeline is not None:
                snap = pipeline.snapshot()
                state = snapshot_from_pipeline(snap, mode="live", elapsed_s=elapsed, page=args.page)
                if page_needs_camera_frames(args.page):
                    raw_frames = {k: v.get("frame") for k, v in (snap.get("cameras", {}) or {}).items() if v.get("frame") is not None}
                    display_frames = {}
                    for panel_role in ("front_main", "rear_left", "rear_right"):
                        source_role = resolve_camera_display_role(panel_role, helmet_calibration)
                        frame = raw_frames.get(source_role)
                        if frame is not None:
                            display_frames[panel_role] = apply_camera_display_transform(frame, source_role, helmet_calibration)
                    state["_frames"] = display_frames
                else:
                    state["_frames"] = {}
                state["helmet_mount_calibration"] = helmet_state
            elif mirror_mode:
                state = read_state_json(ROOT / args.web_state_out) or demo_snapshot(elapsed, "fusion_danger_demo")
                state["mode"] = "MIRROR"
                state["mirror_mode"] = True
                state["mirror_reason"] = mirror_reason
                state["helmet_mount_calibration"] = helmet_state
            else:
                state = demo_snapshot(elapsed, "fusion_danger_demo")
                state["mode"] = "REPLAY" if args.mode == "replay" else "DEMO"
                state["helmet_mount_calibration"] = helmet_state
            if getattr(args, "g60_replay", ""):
                replay_state = read_g60_replay_state(ROOT / args.g60_replay if not Path(args.g60_replay).is_absolute() else Path(args.g60_replay))
                state["g60"] = replay_state
                state["g60_replay"] = {"enabled": True, "source": args.g60_replay, "label": "REPLAY / OUTDOOR LOG / NOT LIVE GNSS"}
            state["page"] = args.page
            state["lang"] = args.lang
            state["presentation"] = presentation
            state["demo_override"] = bool(presentation.get("demo_override"))
            state["helmet_mount_calibration"] = helmet_state
            state["device_probe"] = device_probe
            state["device_open_policy"] = {"policy": args.device_open_policy, "mirror_mode": mirror_mode, "reason": mirror_reason}
            state["alerts"] = alert_manager.snapshot()
            state = enrich_state(state)
            alert_event = alert_manager.handle_risk((state.get("final_risk") or {}).get("status", "UNKNOWN"), reason="product_console_final_risk")
            if alert_event:
                state["alerts"] = alert_manager.snapshot()
                state["last_alert_event"] = alert_event
            state["ui_perf"] = {
                "ui_fps": ui_fps,
                "target_ui_fps": float(args.target_ui_fps),
                "loop_ms": ui_loop_ms,
                "display_scale": float(args.display_scale),
                "state_write_interval_ms": 200.0,
                "camera_frames_built": bool(state.get("_frames")),
            }
            if show:
                canvas = make_canvas(args, state, colors, args.page)
                cv2.imshow("VisionGuard RC12 Product Console", scale(canvas, args.display_scale))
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
            if args.save_screenshots_dir and (saved == 0 or elapsed - last_save >= max(0.1, args.screenshot_every_sec)):
                saved += save_page(args, colors, state, args.page, saved + 1, elapsed)
                last_save = elapsed
            if elapsed - last_state_write >= 0.2:
                write_state_json(state, ROOT / args.web_state_out)
                last_state_write = elapsed
            ui_tick_count += 1
            now_tick = time.monotonic()
            if now_tick - ui_tick_t >= 1.0:
                ui_fps = ui_tick_count / max(now_tick - ui_tick_t, 1e-6)
                ui_tick_t = now_tick
                ui_tick_count = 0
            ui_loop_ms = (time.monotonic() - loop_t0) * 1000.0
            target_interval = 1.0 / max(1.0, float(args.target_ui_fps))
            sleep_s = max(0.001, target_interval - (time.monotonic() - loop_t0))
            time.sleep(sleep_s if show else max(0.05, sleep_s))
    finally:
        alert_manager.close()
        if pipeline is not None:
            pipeline.stop()
        if show:
            cv2.destroyAllWindows()
    print(f"RC12_PRODUCT_CONSOLE_DONE main_flow_ok=True screenshots={saved} intel_alerts_enabled={alert_manager.enabled} alerts_armed={alert_manager.is_armed} hardware_requires_arm=True no_nano_control=True no_voice_commands=True")
    return 0



def read_g60_replay_state(path: Path) -> Dict[str, Any]:
    state: Dict[str, Any] = {
        "mode": "REPLAY",
        "replay_source": str(path),
        "replay_label": "OUTDOOR_LOG",
        "not_live_gnss": True,
        "opened": False,
        "serial_open": False,
        "status": "G60_UNAVAILABLE",
        "status_text": "G60_UNAVAILABLE",
        "fix_valid": False,
        "no_fix_no_risk": True,
        "course_display_only": True,
        "risk_contribution": 0.0,
    }
    if not path.exists():
        state["error"] = f"g60_replay_not_found:{path}"
        return state
    try:
        if path.suffix.lower() == ".csv":
            rows = list(csv.DictReader(path.open("r", encoding="utf-8", newline="")))
            if rows:
                last = rows[-1]
                def num(key: str):
                    try:
                        value = last.get(key)
                        return float(value) if value not in (None, "") else None
                    except Exception:
                        return None
                state.update({
                    "status": "G60_FIX",
                    "status_text": "G60_FIX",
                    "fix_valid": str(last.get("fix_valid", "true")).lower() in {"true", "1", "yes"},
                    "latitude_deg": num("latitude_deg"),
                    "longitude_deg": num("longitude_deg"),
                    "altitude_m": num("altitude_m"),
                    "fix_quality": int(float(last.get("fix_quality") or 0)),
                    "rmc_status": last.get("rmc_status") or "A",
                    "num_satellites": int(float(last.get("num_satellites") or 0)),
                    "satellites_in_view": int(float(last.get("satellites_in_view") or 0)),
                    "hdop": num("hdop"),
                    "pdop": num("pdop"),
                    "vdop": num("vdop"),
                    "speed_kmh": num("speed_kmh"),
                    "speed_mps": num("speed_mps"),
                    "course_deg": num("course_deg"),
                    "distance_m": num("distance_m"),
                    "max_speed_kmh": max([float(r.get("speed_kmh") or 0) for r in rows] or [0]),
                    "fix_valid_samples": len(rows),
                    "nmea_online": True,
                    "live_state": "REPLAY_OUTDOOR_LOG",
                })
        else:
            gstate = initial_g60_state()
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                gstate = update_g60_state(gstate, parse_nmea_line(line))
            state.update(gstate)
            state.update({"status": gstate.get("truth_label", "G60_NO_FIX"), "status_text": gstate.get("truth_label", "G60_NO_FIX"), "opened": False, "serial_open": False, "mode": "REPLAY", "replay_label": "OUTDOOR_LOG", "not_live_gnss": True, "live_state": "REPLAY_OUTDOOR_LOG"})
    except Exception as exc:
        state["error"] = f"g60_replay_read_failed:{exc}"
    return state

def read_state_json(path: Path) -> Dict[str, Any] | None:
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
    except Exception:
        return None
    return None


KEY_TO_PAGE = {
    ord("1"): "overview",
    ord("2"): "cameras",
    ord("3"): "h30_imu",
    ord("4"): "g60_gnss",
    ord("5"): "lidar",
    ord("6"): "yolo_openvino",
    ord("7"): "topology",
    ord("8"): "readiness",
    ord("9"): "voice_health",
    ord("t"): "truthfulness",
    ord("T"): "truthfulness",
    ord("0"): "demo",
}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VisionGuard RC12 Product Console")
    p.add_argument("--mode", choices=("live", "replay", "demo"), default="demo")
    p.add_argument("--device-open-policy", choices=("auto", "live", "mirror"), default="auto", help="auto mirrors latest state when another VisionGuard process owns live devices")
    p.add_argument("--page", choices=SUPPORTED_PAGES, default="overview")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--seconds", type=float, default=3.0)
    p.add_argument("--window-width", type=int, default=1920)
    p.add_argument("--window-height", type=int, default=1080)
    p.add_argument("--display-scale", type=float, default=1.0)
    p.add_argument("--fullscreen", action="store_true")
    p.add_argument("--theme", choices=("product", "high-contrast"), default="product")
    p.add_argument("--lang", choices=("zh", "en"), default=os.environ.get("VISIONGUARD_LANG", "zh"))
    p.add_argument("--target-ui-fps", type=float, default=30.0)
    p.add_argument("--save-screenshots-dir", default="")
    p.add_argument("--screenshot-every-sec", type=float, default=1.0)
    p.add_argument("--web-state-out", default="reports/rc12/latest_state.json")
    p.add_argument("--helmet-calibration", default=os.environ.get("VISIONGUARD_HELMET_CALIBRATION", "configs/helmet_mount_calibration.json"))
    p.add_argument("--arm-alerts", action="store_true", help="Manually arm Intel-side alerts; Nano/Arduino is never controlled")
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
    p.add_argument("--g60-replay", default="", help="Replay a real outdoor G60 parsed_fix.csv or raw_nmea.log; marked as REPLAY / NOT LIVE GNSS")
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
    p.add_argument("--yolo-every-n", type=int, default=1)
    p.add_argument("--yolo-target-fps", type=float, default=10.0)
    p.add_argument("--class-profile", default="safety")
    p.add_argument("--det-thres", type=float, default=0.20)


def should_show(args: argparse.Namespace) -> bool:
    return bool(not args.headless and cv2 is not None and np is not None and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")))


def make_canvas(args: argparse.Namespace, state: Dict[str, Any], colors: Dict[str, tuple[int, int, int]], page: str) -> Any:
    canvas = np.zeros((args.window_height, args.window_width, 3), dtype=np.uint8)
    render_product_page(canvas, state, page, colors)
    return canvas


def save_page(args: argparse.Namespace, colors: Dict[str, tuple[int, int, int]], state: Dict[str, Any], page: str, index: int, elapsed: float) -> int:
    out_dir = ROOT / args.save_screenshots_dir if not Path(args.save_screenshots_dir).is_absolute() else Path(args.save_screenshots_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"rc12_{str(state.get('mode','demo')).lower()}_{page}_{index:06d}_{int(elapsed * 1000):06d}.png"
    ok = cv2.imwrite(str(path), make_canvas(args, state, colors, page))
    print(f"RC12_SCREENSHOT_{'SAVED' if ok else 'WARNING'} path={path}")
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
    interpolation = cv2.INTER_AREA if factor < 1.0 else cv2.INTER_LINEAR
    return cv2.resize(canvas, (max(1, int(canvas.shape[1] * factor)), max(1, int(canvas.shape[0] * factor))), interpolation=interpolation)


def summary(s: Dict[str, Any]) -> str:
    return (
        "RC12_PRODUCT_STATUS "
        f"mode={s.get('mode')} page={s.get('page')} final={s.get('final_risk', {}).get('status')} "
        f"lidar={s.get('lidar', {}).get('status')} h30={s.get('h30', {}).get('status')} "
        f"g60={s.get('g60', {}).get('status')} yolo={s.get('yolo', {}).get('device')} "
        "intel_alerts_enabled=True hardware_requires_arm=True no_nano_control=True no_voice_commands=True"
    )


if __name__ == "__main__":
    raise SystemExit(main())
