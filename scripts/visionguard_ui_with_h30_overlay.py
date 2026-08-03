#!/usr/bin/env python3
"""Stage G optional H30 UI overlay for VisionGuard.

This wrapper is intentionally display-only. It does not call risk fusion, alert,
TTC, YOLO, NPU, LiDAR, or camera code. H30 serial is opened only when
--enable-h30-ui is provided.
"""

from __future__ import annotations

import argparse
import math
import os
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

try:
    import cv2
    import numpy as np
except Exception:  # pragma: no cover - headless text mode can still run
    cv2 = None
    np = None

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from visionguard.imu.h30_adapter import (  # noqa: E402
    DEFAULT_H30_YIS_BAUD,
    DEFAULT_H30_YIS_PORT,
    H30Pose,
    H30PoseAdapter,
    pose_from_frame,
)

WINDOW_NAME = "VisionGuard H30 Stage G Overlay"
H30_UI_ENABLED_DEFAULT = False
H30_DISPLAY_ONLY = True
H30_FUSION_ENABLED = False
H30_ALERT_ENABLED = False


@dataclass
class OverlayState:
    status: str = "H30 DISABLED"
    pose: H30Pose | None = None
    frames_seen: int = 0
    valid_frames: int = 0
    invalid_frames: int = 0
    unavailable_count: int = 0
    serial_opened: bool = False
    error: str | None = None

    @property
    def valid_rate(self) -> float:
        return self.valid_frames / self.frames_seen if self.frames_seen else 0.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Optional display-only H30 UI overlay for Stage G.")
    parser.add_argument("--seconds", type=float, default=5.0, help="Run duration in seconds; <=0 runs until q/Ctrl+C.")
    parser.add_argument("--headless", action="store_true", help="Do not open an OpenCV window; print overlay state only.")
    parser.add_argument("--display-scale", type=float, default=1.0, help="Scale OpenCV preview window only.")
    parser.add_argument("--enable-h30-ui", action="store_true", default=H30_UI_ENABLED_DEFAULT, help="Open H30 read-only and show pose overlay.")
    parser.add_argument("--h30-port", default=DEFAULT_H30_YIS_PORT, help="H30 serial path or by-id path.")
    parser.add_argument("--h30-baud", type=int, default=DEFAULT_H30_YIS_BAUD, help="H30 serial baud rate.")
    parser.add_argument("--h30-display-only", action="store_true", default=True, help="Stage G display-only flag; H30 never feeds fusion/alerts.")
    return parser.parse_args()


def fmt(value: float | None, digits: int = 3) -> str:
    if value is None:
        return "n/a"
    try:
        value = float(value)
    except Exception:
        return "n/a"
    if not math.isfinite(value):
        return "n/a"
    return f"{value:+.{digits}f}" if value < 0 else f"{value:.{digits}f}"


def mean(values: Iterable[float | None]) -> float | None:
    clean = []
    for value in values:
        if value is None:
            continue
        value = float(value)
        if math.isfinite(value):
            clean.append(value)
    return statistics.fmean(clean) if clean else None


def has_display() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def print_flags() -> None:
    print(f"H30_UI_ENABLED_DEFAULT={H30_UI_ENABLED_DEFAULT}")
    print(f"H30_DISPLAY_ONLY={H30_DISPLAY_ONLY}")
    print(f"H30_FUSION_ENABLED={H30_FUSION_ENABLED}")
    print(f"H30_ALERT_ENABLED={H30_ALERT_ENABLED}")


def update_h30_state(adapter: H30PoseAdapter | None, state: OverlayState) -> None:
    if adapter is None:
        state.status = "H30 DISABLED"
        return
    try:
        frames = adapter.reader.read_frames(1, timeout_s=0.2, chunk_size=67)
    except Exception as exc:
        state.unavailable_count += 1
        state.status = "H30 UNAVAILABLE"
        state.error = str(exc)
        return
    if not frames:
        state.unavailable_count += 1
        state.status = "H30 UNAVAILABLE"
        state.error = "no_frame"
        return
    pose = pose_from_frame(frames[-1])
    state.pose = pose
    state.frames_seen += 1
    if pose.valid:
        state.valid_frames += 1
        state.status = "H30 OK"
    else:
        state.invalid_frames += 1
        state.status = "H30 INVALID"


def print_overlay_line(state: OverlayState) -> None:
    pose = state.pose
    pitch = fmt(pose.pitch_deg if pose else None)
    roll = fmt(pose.roll_deg if pose else None)
    yaw = fmt(pose.yaw_deg if pose else None)
    accel = fmt(pose.accel_norm if pose else None)
    quat = fmt(pose.quat_norm if pose else None)
    valid = pose.valid if pose else False
    print(
        f"{state.status} pitch={pitch} roll={roll} yaw={yaw} "
        f"valid={valid} valid_rate={state.valid_rate * 100:.1f}% "
        f"accel={accel} quat={quat} DISPLAY_ONLY | FUSION OFF | ALERT OFF"
    )


def draw_canvas(state: OverlayState, enabled: bool) -> "np.ndarray":
    canvas = np.zeros((360, 900, 3), dtype=np.uint8)
    canvas[:] = (17, 21, 27)
    color = {
        "H30 OK": (74, 222, 128),
        "H30 INVALID": (250, 204, 21),
        "H30 UNAVAILABLE": (248, 113, 113),
        "H30 DISABLED": (148, 163, 184),
    }.get(state.status, (148, 163, 184))
    cv2.rectangle(canvas, (20, 20), (880, 340), (52, 65, 82), 2)
    cv2.putText(canvas, "VisionGuard Stage G", (44, 70), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (238, 242, 245), 2, cv2.LINE_AA)
    cv2.putText(canvas, "Optional H30 UI Overlay", (44, 108), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (184, 196, 210), 1, cv2.LINE_AA)
    cv2.putText(canvas, state.status, (44, 162), cv2.FONT_HERSHEY_SIMPLEX, 1.05, color, 2, cv2.LINE_AA)
    pose = state.pose
    line1 = (
        f"pitch={fmt(pose.pitch_deg if pose else None)}  "
        f"roll={fmt(pose.roll_deg if pose else None)}  "
        f"yaw={fmt(pose.yaw_deg if pose else None)}"
    )
    line2 = (
        f"valid_rate={state.valid_rate * 100:.1f}%  "
        f"accel={fmt(pose.accel_norm if pose else None)}  "
        f"quat={fmt(pose.quat_norm if pose else None)}"
    )
    line3 = "DISPLAY ONLY | FUSION OFF | ALERT OFF"
    line4 = "H30 serial opened" if state.serial_opened else ("H30 serial not opened" if not enabled else "H30 unavailable")
    cv2.putText(canvas, line1, (44, 215), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (226, 232, 240), 2, cv2.LINE_AA)
    cv2.putText(canvas, line2, (44, 255), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (203, 213, 225), 1, cv2.LINE_AA)
    cv2.putText(canvas, line3, (44, 296), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (125, 211, 252), 1, cv2.LINE_AA)
    cv2.putText(canvas, line4, (590, 310), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (148, 163, 184), 1, cv2.LINE_AA)
    return canvas


def summarize(state: OverlayState, valid_poses: list[H30Pose], enabled: bool) -> None:
    print(
        "SUMMARY "
        f"ui_ok=True h30_ui_enabled={enabled} h30_serial_opened={state.serial_opened} "
        f"frames_seen={state.frames_seen} valid_frames={state.valid_frames} "
        f"invalid_frames={state.invalid_frames} unavailable_count={state.unavailable_count} "
        f"valid_rate={state.valid_rate:.3f} "
        f"pitch_mean={fmt(mean(p.pitch_deg for p in valid_poses), 6)} "
        f"roll_mean={fmt(mean(p.roll_deg for p in valid_poses), 6)} "
        f"yaw_mean={fmt(mean(p.yaw_deg for p in valid_poses), 6)} "
        f"accel_norm_mean={fmt(mean(p.accel_norm for p in valid_poses), 6)} "
        f"quat_norm_mean={fmt(mean(p.quat_norm for p in valid_poses), 6)} "
        f"H30_DISPLAY_ONLY={H30_DISPLAY_ONLY} "
        f"H30_FUSION_ENABLED={H30_FUSION_ENABLED} "
        f"H30_ALERT_ENABLED={H30_ALERT_ENABLED}"
    )


def main() -> int:
    args = parse_args()
    print("VisionGuard Stage G H30 UI overlay")
    print_flags()
    print(f"H30_UI_ENABLED={args.enable_h30_ui}")
    if not args.h30_display_only:
        print("WARNING Stage G forces display-only behavior regardless of flag value")

    headless = bool(args.headless or not has_display() or cv2 is None or np is None)
    if headless:
        print("UI_MODE=headless")
    else:
        print("UI_MODE=opencv")

    adapter: H30PoseAdapter | None = None
    state = OverlayState(status="H30 DISABLED")
    valid_poses: list[H30Pose] = []

    if args.enable_h30_ui:
        adapter = H30PoseAdapter(port=args.h30_port, baud=args.h30_baud, timeout=0.1)
        try:
            adapter.open()
            time.sleep(0.5)
            adapter.reset_input_buffer()
            state.serial_opened = True
            print("H30_SERIAL_OPENED=True")
        except Exception as exc:
            state.status = "H30 UNAVAILABLE"
            state.error = str(exc)
            state.unavailable_count += 1
            print(f"H30_UNAVAILABLE reason=open_failed detail={exc}")
            print("H30_SERIAL_OPENED=False")
            adapter.close()
            adapter = None
    else:
        print("H30 UI disabled")
        print("H30_SERIAL_OPENED=False")

    start = time.monotonic()
    next_log = start
    try:
        while args.seconds <= 0 or time.monotonic() - start < args.seconds:
            update_h30_state(adapter, state)
            if state.pose is not None and state.pose.valid:
                valid_poses.append(state.pose)
            if time.monotonic() >= next_log:
                print_overlay_line(state)
                next_log = time.monotonic() + 1.0
            if not headless:
                canvas = draw_canvas(state, args.enable_h30_ui)
                if args.display_scale != 1.0:
                    canvas = cv2.resize(canvas, None, fx=args.display_scale, fy=args.display_scale, interpolation=cv2.INTER_AREA)
                cv2.imshow(WINDOW_NAME, canvas)
                key = cv2.waitKey(1) & 0xFF
                if key in (27, ord("q"), ord("Q")):
                    break
            else:
                time.sleep(0.05)
    except KeyboardInterrupt:
        print("INTERRUPTED_BY_USER=True")
    finally:
        if adapter is not None:
            adapter.close()
        if not headless and cv2 is not None:
            cv2.destroyAllWindows()

    summarize(state, valid_poses, args.enable_h30_ui)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
