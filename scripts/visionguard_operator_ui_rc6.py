#!/usr/bin/env python3
"""Operator-facing RC6 UI wrapper.

This wrapper adds operator UI mode handling and clear headless status banners, then
runs the RC6 console without changing RC6 fusion rules or sensor drivers.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _extract_ui_mode(argv: list[str]) -> tuple[str, list[str]]:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--ui-mode", choices=("compact", "full", "debug"), default="full")
    known, remaining = parser.parse_known_args(argv)
    return known.ui_mode, remaining


def _print_operator_banner(ui_mode: str, argv: list[str]) -> None:
    enabled_h30 = "--enable-h30-ui" in argv or "--enable-h30-record" in argv or "--enable-h30-shadow-risk" in argv or "--enable-h30-fusion" in argv
    enabled_g60 = "--enable-g60-ui" in argv or "--enable-g60-record" in argv or "--enable-g60-shadow-context" in argv or "--enable-g60-fusion" in argv
    h30_fusion = "--enable-h30-fusion" in argv
    g60_fusion = "--enable-g60-fusion" in argv
    h30_alert = "--enable-h30-alerts" in argv
    g60_alert = "--enable-g60-alerts" in argv
    recording = "--enable-h30-record" in argv or "--enable-g60-record" in argv
    print("VisionGuard RC6 Operator UI")
    print(f"operator_ui_mode={ui_mode}")
    print("cards=BASE_RISK,FINAL_RISK,LiDAR,H30,G60,YOLO,Recording,RiskSources")
    print("BASE/FINAL risk will be reported by RC6 runtime logs")
    print("LiDAR card: nearest/front/left/right/back, packets, points")
    print(f"H30 card enabled={enabled_h30} fusion={h30_fusion} alert={h30_alert} YAW_DISPLAY_ONLY=True")
    print(f"G60 card enabled={enabled_g60} fusion={g60_fusion} alert={g60_alert} NO_FIX_NO_RISK=True COURSE_DISPLAY_ONLY=True")
    print("YOLO card: yolo_mode/yolo_device/detections_count from runtime arguments/logs")
    print(f"Recording card enabled={recording} record_dir=recordings/rc6")
    print("Risk sources card: BASE_*, H30_POSE_*, G60_* context when present")
    print("ALERTS_DEFAULT_OFF=True")


def main() -> int:
    ui_mode, remaining = _extract_ui_mode(sys.argv[1:])
    _print_operator_banner(ui_mode, remaining)
    import importlib.util

    rc6_path = ROOT / "scripts" / "visionguard_final_console_rc6_h30_g60_fusion.py"
    spec = importlib.util.spec_from_file_location("visionguard_rc6_console", rc6_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load RC6 console: {rc6_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    old_argv = sys.argv[:]
    try:
        sys.argv = [str(rc6_path), *remaining]
        return int(module.main())
    finally:
        sys.argv = old_argv


if __name__ == "__main__":
    raise SystemExit(main())
