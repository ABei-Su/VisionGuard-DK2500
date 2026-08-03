#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.alert.alert_policy import build_alert_command
from visionguard.alert.gpio_alert import GPIOAlertOutput
from visionguard.alert.mock_alert import MockAlertOutput
from visionguard.config import load_config, setup_logging
from visionguard.fusion.types import SpatialAwarenessState

LOGGER = logging.getLogger("test_alert")


def main() -> int:
    parser = argparse.ArgumentParser(description="Test VisionGuard alert output policy and mock/GPIO shells.")
    parser.add_argument("--mode", choices=("mock", "real"), default="mock")
    parser.add_argument("--pattern", choices=("notice", "warning", "danger", "rear_left", "rear_right", "front"), default="warning")
    parser.add_argument("--duration", type=float, default=3.0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    config = load_config()
    setup_logging(config)
    alert_cfg = dict(config.get("alert", {}))
    alert_cfg["mode"] = args.mode
    output = MockAlertOutput(alert_cfg) if args.mode == "mock" else GPIOAlertOutput(alert_cfg, dry_run=args.dry_run)
    output.open()
    try:
        state = _state_for_pattern(args.pattern)
        command = build_alert_command(state, alert_cfg, voice_command=state.voice_command)
        output.apply(command)
        LOGGER.info(
            "PASS alert pattern=%s command=%s left=%.2f right=%.2f buzzer=%s led=%s/%s repeat=%.1fhz suppressed=%s duration=%dms reason=%s",
            args.pattern,
            command.pattern,
            command.left_motor_strength,
            command.right_motor_strength,
            command.buzzer_enabled,
            command.led_enabled,
            command.led_mode,
            command.repeat_hz,
            command.suppressed,
            command.duration_ms,
            command.reason,
        )
        time.sleep(max(0.0, min(args.duration, 1.0)))
    finally:
        output.close()
    return 0


def _state_for_pattern(pattern: str) -> SpatialAwarenessState:
    now = time.time()
    if pattern == "danger":
        return SpatialAwarenessState(now, risk_level="DANGER", nearest_obstacle_distance_m=0.6, nearest_obstacle_angle_deg=0, nearest_obstacle_zone="front", front_clearance_m=0.6, reasons=["front danger dry run"])
    if pattern == "front":
        return SpatialAwarenessState(now, risk_level="WARNING", nearest_obstacle_distance_m=1.4, nearest_obstacle_angle_deg=0, nearest_obstacle_zone="front", front_clearance_m=1.4, reasons=["front warning dry run"])
    if pattern == "rear_left":
        return SpatialAwarenessState(now, risk_level="WARNING", nearest_obstacle_distance_m=1.5, nearest_obstacle_angle_deg=140, nearest_obstacle_zone="rear_left", rear_clearance_m=1.5, reasons=["rear left warning dry run"])
    if pattern == "rear_right":
        return SpatialAwarenessState(now, risk_level="WARNING", nearest_obstacle_distance_m=1.5, nearest_obstacle_angle_deg=220, nearest_obstacle_zone="rear_right", rear_clearance_m=1.5, reasons=["rear right warning dry run"])
    if pattern == "notice":
        return SpatialAwarenessState(now, risk_level="NOTICE", nearest_obstacle_distance_m=3.0, nearest_obstacle_angle_deg=80, nearest_obstacle_zone="left", reasons=["notice dry run"])
    return SpatialAwarenessState(now, risk_level="WARNING", nearest_obstacle_distance_m=1.8, nearest_obstacle_angle_deg=90, nearest_obstacle_zone="left", left_clearance_m=1.8, reasons=["warning dry run"])


if __name__ == "__main__":
    raise SystemExit(main())
