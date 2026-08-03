#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Replay a VisionGuard raw dataset session without opening real cameras.")
    parser.add_argument("--session", required=True)
    parser.add_argument("--output-log", default="reports/visionguard_replay.jsonl")
    parser.add_argument("--save-video", default="")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--yolo-mode", choices=("off", "mock", "auto"), default="off")
    args = parser.parse_args()

    session = _root(args.session)
    lidar_dir = session / "lidar"
    front_dir = session / "front"
    output_log = _root(args.output_log)
    output_log.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    lidar_files = sorted(lidar_dir.glob("*.json"))
    for idx, lidar_file in enumerate(lidar_files, start=1):
        lidar = json.loads(lidar_file.read_text(encoding="utf-8"))
        front_image = front_dir / lidar_file.with_suffix(".jpg").name
        nearest = lidar.get("nearest_mm")
        status = _status_from_lidar(nearest)
        high_risk = 1 if args.yolo_mode == "mock" and idx % 5 == 0 else 0
        if status == "UNKNOWN" and high_risk:
            status = "WARNING"
        row = {
            "timestamp": time.time(),
            "frame": idx,
            "front_image": str(front_image) if front_image.exists() else "",
            "status": status,
            "risk_score": _score(status),
            "nearest_mm": nearest,
            "front_mm": lidar.get("front_mm"),
            "left_mm": lidar.get("left_mm"),
            "right_mm": lidar.get("right_mm"),
            "back_mm": lidar.get("back_mm"),
            "active_sector": lidar.get("active_sector"),
            "high_risk_object_count": high_risk,
            "blocked_class_count": 0,
            "yolo_fps": None,
            "reason": "replay LiDAR summary",
        }
        rows.append(row)
    output_log.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    print(f"REPLAY_LOG={output_log}")
    print(f"TOTAL_FRAMES={len(rows)}")
    return 0


def _status_from_lidar(nearest: object) -> str:
    if nearest is None:
        return "UNKNOWN"
    value = float(nearest)
    if value <= 500:
        return "DANGER"
    if value <= 1000:
        return "WARNING"
    return "SAFE"


def _score(status: str) -> int:
    return {"SAFE": 20, "WARNING": 60, "DANGER": 90, "UNKNOWN": 20}.get(status, 20)


def _root(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


if __name__ == "__main__":
    raise SystemExit(main())

