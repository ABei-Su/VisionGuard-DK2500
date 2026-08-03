#!/usr/bin/env python3
"""Replay a V4 raw dataset session without opening real hardware."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Replay V4 raw dataset and emit no-label evaluation records.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", default="reports/replay_log.jsonl")
    parser.add_argument("--save-video", default="")
    parser.add_argument("--model", default="teacher")
    args = parser.parse_args()
    input_dir = _root(args.input)
    output = _root(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for idx, lidar_json in enumerate(sorted((input_dir / "lidar").glob("*.json")), start=1):
        lidar = json.loads(lidar_json.read_text(encoding="utf-8"))
        nearest = lidar.get("nearest_mm")
        status = _status(nearest)
        row = {
            "timestamp": time.time(),
            "frame": idx,
            "status": status,
            "nearest_mm": nearest,
            "active_sector": lidar.get("active_sector"),
            "camera_online": True,
            "pseudo_label_count": 0,
            "filtered_class_count": 0,
            "stable_track_count": 0,
            "ttc_available": False,
            "lidar_camera_consistent": False,
            "potential_false_positive": False,
            "blocked_class_count": 0,
            "model": args.model,
        }
        rows.append(row)
    output.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    print(f"REPLAY_LOG={output}")
    print(f"FRAMES={len(rows)}")
    return 0


def _status(nearest: object) -> str:
    if nearest is None:
        return "UNKNOWN"
    value = float(nearest)
    if value <= 500:
        return "DANGER"
    if value <= 1000:
        return "WARNING"
    return "SAFE"


def _root(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


if __name__ == "__main__":
    raise SystemExit(main())

