#!/usr/bin/env python3
"""Replay RC6 CSV recordings without opening cameras or serial ports."""
from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Replay an RC6 recording CSV offline.")
    parser.add_argument("--csv", required=True)
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--ui-mode", choices=("compact", "full", "debug"), default="full")
    parser.add_argument("--display-scale", type=float, default=0.8)
    parser.add_argument("--seconds", type=float, default=0.0)
    parser.add_argument("--loop", action="store_true")
    args = parser.parse_args()

    path = Path(args.csv)
    if not path.is_absolute():
        path = ROOT / path
    rows = _read_rows(path)
    if not rows:
        print(f"NO_ROWS csv={path}")
        return 1
    show_window = (not args.headless) and bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    if show_window:
        try:
            import cv2  # type: ignore
            import numpy as np  # type: ignore
        except Exception:
            show_window = False
            cv2 = None
            np = None
    else:
        cv2 = None
        np = None
    if not show_window and not args.headless:
        print("NO_DISPLAY_FALLBACK_HEADLESS")

    print(f"REPLAY_START csv={path} rows={len(rows)} ui_mode={args.ui_mode} headless={not show_window}")
    printed_sec = -1
    start_ts = _float(rows[0].get("timestamp_s")) or 0.0
    wall_start = time.monotonic()
    while True:
        for row in rows:
            ts = _float(row.get("timestamp_s")) or start_ts
            elapsed = max(0.0, ts - start_ts)
            if args.seconds > 0 and elapsed > args.seconds:
                print("REPLAY_DONE seconds_limit_reached=True")
                return 0
            target_wall = wall_start + elapsed / max(0.01, args.speed)
            now = time.monotonic()
            if target_wall > now:
                time.sleep(min(0.1, target_wall - now))
            sec = int(elapsed)
            if sec != printed_sec:
                printed_sec = sec
                print(_line(elapsed, row))
            if show_window and cv2 is not None and np is not None:
                canvas = _canvas(np, cv2, elapsed, row, args.ui_mode)
                cv2.imshow("VisionGuard RC6 Replay", cv2.resize(canvas, None, fx=args.display_scale, fy=args.display_scale))
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    print("REPLAY_DONE user_exit=True")
                    cv2.destroyAllWindows()
                    return 0
        if not args.loop:
            break
        wall_start = time.monotonic()
    if show_window and cv2 is not None:
        cv2.destroyAllWindows()
    print("REPLAY_DONE")
    return 0


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def _line(elapsed: float, row: dict[str, str]) -> str:
    return (
        f"elapsed={elapsed:.1f}s base={row.get('base_risk_status','')} final={row.get('final_risk_status','')} "
        f"nearest={row.get('lidar_nearest_mm','')}mm H30={row.get('h30_pose_status','')} "
        f"pitch={row.get('h30_pitch_deg','')} roll={row.get('h30_roll_deg','')} yaw={row.get('h30_yaw_deg','')} "
        f"G60={row.get('g60_status','')} fix={row.get('g60_fix_valid','')} sats={row.get('g60_num_satellites','')} "
        f"antenna={row.get('g60_antenna_status','')} sources={row.get('risk_sources','')}"
    )


def _canvas(np: Any, cv2: Any, elapsed: float, row: dict[str, str], ui_mode: str) -> Any:
    canvas = np.zeros((720, 1280, 3), dtype=np.uint8)
    canvas[:] = (18, 22, 28)
    cv2.putText(canvas, "VisionGuard RC6 Replay", (24, 44), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (235, 240, 245), 2, cv2.LINE_AA)
    cv2.putText(canvas, f"elapsed={elapsed:.1f}s BASE={row.get('base_risk_status','')} FINAL={row.get('final_risk_status','')}", (24, 88), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (90, 220, 255), 2, cv2.LINE_AA)
    lines = [
        f"LiDAR nearest/front/left/right/back: {row.get('lidar_nearest_mm','')} / {row.get('lidar_front_mm','')} / {row.get('lidar_left_mm','')} / {row.get('lidar_right_mm','')} / {row.get('lidar_back_mm','')}",
        f"H30 {row.get('h30_pose_status','')} pitch={row.get('h30_pitch_deg','')} roll={row.get('h30_roll_deg','')} yaw={row.get('h30_yaw_deg','')} | yaw display only",
        f"G60 {row.get('g60_status','')} fix={row.get('g60_fix_valid','')} sats={row.get('g60_num_satellites','')} in_view={row.get('g60_satellites_in_view','')} antenna={row.get('g60_antenna_status','')} | no-fix no risk | course display only",
        f"Risk sources: {row.get('risk_sources','')}",
    ]
    y = 145
    for line in lines:
        cv2.putText(canvas, line[:110], (24, y), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (220, 226, 232), 1, cv2.LINE_AA)
        y += 40
    if ui_mode == "debug":
        cv2.putText(canvas, f"row keys={len(row)} replay does not open hardware", (24, 650), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (170, 180, 190), 1, cv2.LINE_AA)
    return canvas


def _float(value: Any) -> float | None:
    try:
        if value in (None, ""):
            return None
        return float(value)
    except Exception:
        return None


if __name__ == "__main__":
    raise SystemExit(main())
