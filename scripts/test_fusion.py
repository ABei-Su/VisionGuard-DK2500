#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import logging
import time

from visionguard.config import load_config, setup_logging
from visionguard.fusion.risk_fusion import RiskFusion
from visionguard.types import Detection, RadarData, TofData


LOGGER = logging.getLogger("test_fusion")


def main() -> int:
    config = load_config()
    setup_logging(config)
    fusion_config = dict(config.get("fusion", {}))
    fusion_config["warning_distance_m"] = config["tof"].get("warning_distance_m", 2.0)
    fusion_config["danger_distance_m"] = config["tof"].get("danger_distance_m", 1.0)
    fusion = RiskFusion(fusion_config)
    clear_radar = RadarData(time.time(), False, False, False, None, None, 0, 0)
    cases = [
        ("SAFE", TofData(time.time(), 6.0, 6000, 800, True), clear_radar, []),
        ("WARNING", TofData(time.time(), 1.6, 1600, 900, True), clear_radar, []),
        ("DANGER", TofData(time.time(), 0.7, 700, 1200, True), clear_radar, []),
        ("WARNING", TofData(time.time(), 5.0, 5000, 700, True), RadarData(time.time(), True, True, False, 2.5, None, 70, 0), []),
        ("WARNING", TofData(time.time(), 5.0, 5000, 700, True), clear_radar, [Detection(0, "person", 0.8, 10, 10, 80, 140, 2.8)]),
    ]
    failed = False
    for expected, tof, radar, detections in cases:
        state = fusion.update(tof, radar, detections, None, None, fps=20)
        ok = state.risk_level == expected or (expected == "SAFE" and state.risk_level == "NOTICE")
        LOGGER.info("%s expected=%s got=%s reason=%s", "PASS" if ok else "FAIL", expected, state.risk_level, state.risk_reason)
        failed = failed or not ok
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
