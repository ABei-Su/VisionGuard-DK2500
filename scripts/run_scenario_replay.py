#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import logging
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.alert.alert_policy import build_alert_command
from visionguard.config import load_config, setup_logging
from visionguard.fusion.risk_fusion import RiskFusion
from visionguard.fusion.spatial_awareness import compute_spatial_awareness
from visionguard.hud.hud_display import HUDDisplay
from visionguard.simulation.scenarios import available_scenarios, get_scenario


LOGGER = logging.getLogger("run_scenario_replay")
CAMERA_NAMES = ("front_main", "rear_left", "rear_right")


def main() -> int:
    parser = argparse.ArgumentParser(description="Replay VisionGuard no-hardware simulation scenarios.")
    parser.add_argument("--scenario", choices=available_scenarios(), default="safe_cruise")
    parser.add_argument("--duration", type=float, default=30.0)
    parser.add_argument("--fps", type=float, default=20.0)
    parser.add_argument("--no-hud", action="store_true")
    parser.add_argument("--output", default="", help="Optional MP4 output path, e.g. data/scenario_replay.mp4")
    parser.add_argument("--save-csv", default="", help="Optional CSV summary output path")
    parser.add_argument("--output-csv", default="", help="Alias for --save-csv")
    parser.add_argument("--seed", type=int, default=7, help="Deterministic mock scenario seed")
    args = parser.parse_args()

    config = load_config()
    setup_logging(config)
    fusion_config = dict(config.get("fusion", {}))
    fusion_config["warning_distance_m"] = config.get("tof", {}).get("warning_distance_m", 2.0)
    fusion_config["danger_distance_m"] = config.get("tof", {}).get("danger_distance_m", 1.0)
    fusion = RiskFusion(fusion_config)

    hud_config = dict(config.get("hud", {}))
    hud_config["module_modes"] = {
        "front_main": "mock",
        "rear_left": "mock",
        "rear_right": "mock",
        "imu": "mock",
        "tof": "mock",
        "radar": "mock",
        "voice": "mock",
        "yolo": "mock",
        "lidar": "mock",
        "alert": "mock",
    }
    hud_config["camera_devices"] = {name: "simulation" for name in CAMERA_NAMES}
    hud_config["camera_layout_debug"] = False
    hud = HUDDisplay(hud_config, mock=True)
    scenario = get_scenario(args.scenario, seed=args.seed)

    writer = None
    output_path = Path(args.output) if args.output else None
    if output_path and not output_path.is_absolute():
        output_path = ROOT / output_path
    if output_path:
        writer = _open_writer(output_path, hud.width, hud.height, args.fps)
        if writer is None:
            LOGGER.warning("Could not open MP4 writer for %s. Continuing replay without video output.", output_path)
            output_path = None

    csv_rows: list[dict[str, Any]] = []
    total_frames = max(1, int(args.duration * max(1.0, args.fps)))
    last_log_second = -1
    try:
        for idx in range(total_frames):
            elapsed = idx / max(1.0, args.fps)
            sample = scenario.sample(elapsed, frame_width=640, frame_height=480)
            spatial_state = compute_spatial_awareness(
                sample.detections,
                sample.lidar_summary or sample.lidar_scan,
                sample.imu,
                tof_state=sample.tof,
                radar_state=sample.radar,
                voice_state=sample.voice,
                config=_spatial_config(config, config.get("lidar", {})),
            )
            alert_command = build_alert_command(spatial_state, config.get("alert", {}), sample.voice.command)
            state = fusion.update(sample.tof, sample.radar, sample.detections, sample.imu, sample.voice, fps=args.fps)
            state.extra.update({"lidar_scan": sample.lidar_scan, "lidar_summary": sample.lidar_summary, "spatial_awareness": spatial_state, "alert_command": alert_command})
            frame = hud.render(state, sample.front_main, sample.rear_left, sample.rear_right)
            if writer is not None:
                writer.write(frame)
            current_second = int(elapsed)
            if current_second != last_log_second:
                LOGGER.info(
                    "t=%.1fs scenario=%s risk=%s spatial=%s tof=%.2f lidar=%s radar=%s yolo=%d voice=%s alert=%s reason=%s",
                    elapsed,
                    args.scenario,
                    state.risk_level,
                    spatial_state.risk_level,
                    sample.tof.distance_m or -1.0,
                    _lidar_text(sample.lidar_summary),
                    _radar_text(sample.radar),
                    len(sample.detections),
                    sample.voice.command,
                    alert_command.pattern,
                    "; ".join(spatial_state.reasons[:2]),
                )
                last_log_second = current_second
            csv_rows.append({
                "t": f"{elapsed:.2f}",
                "scenario": args.scenario,
                "risk_level": spatial_state.stable_risk_level,
                "raw_risk_level": spatial_state.raw_risk_level,
                "risk_score": f"{spatial_state.risk_score:.1f}",
                "tof_m": sample.tof.distance_m,
                "nearest_distance": None if sample.lidar_summary is None else sample.lidar_summary.nearest_distance_m,
                "nearest_zone": None if sample.lidar_summary is None else sample.lidar_summary.nearest_zone,
                "yolo_primary_class": spatial_state.yolo_primary_class,
                "detections": len(sample.detections),
                "voice": sample.voice.command,
                "alert_pattern": alert_command.pattern,
                "recommended_action": spatial_state.recommended_action,
                "reasons": "; ".join(spatial_state.reasons),
            })
            if not args.no_hud:
                if not hud.show(state, sample.front_main, sample.rear_left, sample.rear_right, delay_ms=max(1, int(1000 / max(1.0, args.fps)))):
                    LOGGER.info("HUD requested scenario replay exit")
                    break
    finally:
        if writer is not None:
            writer.release()
        hud.close()
    if output_path:
        LOGGER.info("Scenario replay video saved: %s (%s)", output_path, _size_text(output_path))
    csv_arg = args.output_csv or args.save_csv
    if csv_arg:
        csv_path = Path(csv_arg)
        if not csv_path.is_absolute():
            csv_path = ROOT / csv_path
        _write_csv(csv_path, csv_rows)
        LOGGER.info("Scenario replay CSV saved: %s (%s)", csv_path, _size_text(csv_path))
    return 0


def _open_writer(path: Path, width: int, height: int, fps: float) -> Any | None:
    import cv2
    path.parent.mkdir(parents=True, exist_ok=True)
    for fourcc_name in ("mp4v", "avc1", "XVID"):
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*fourcc_name), fps, (width, height))
        if writer.isOpened():
            return writer
        writer.release()
    return None


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("t,scenario,risk\n", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _radar_text(radar: Any) -> str:
    if not radar.human_present:
        return "clear"
    if radar.moving_target:
        return f"moving {radar.moving_distance_m or 0:.1f}m"
    if radar.stationary_target:
        return f"static {radar.stationary_distance_m or 0:.1f}m"
    return "present"


def _lidar_text(summary: Any) -> str:
    if summary is None or summary.nearest_distance_m is None:
        return "n/a"
    return f"{summary.nearest_distance_m:.2f}m@{summary.nearest_angle_deg:.0f}deg"


def _size_text(path: Path) -> str:
    if not path.exists():
        return "missing"
    size = path.stat().st_size
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    return f"{size / 1024:.1f} KB"


def _spatial_config(config: dict, lidar_cfg: dict) -> dict:
    spatial_cfg = dict(lidar_cfg)
    spatial_cfg["legacy_fusion"] = dict(config.get("legacy_fusion", {}))
    spatial_cfg["tof"] = dict(config.get("tof", {}))
    spatial_cfg["radar"] = dict(config.get("radar", {}))
    return spatial_cfg


if __name__ == "__main__":
    raise SystemExit(main())
