from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


@dataclass
class RiskReplaySummary:
    total_frames: int = 0
    status_counts: dict[str, int] = field(default_factory=dict)
    high_risk_object_count: int = 0
    blocked_class_count: int = 0
    lidar_distance_sum: float = 0.0
    lidar_distance_count: int = 0
    yolo_fps_sum: float = 0.0
    yolo_fps_count: int = 0

    @property
    def average_lidar_distance_mm(self) -> float | None:
        if self.lidar_distance_count <= 0:
            return None
        return self.lidar_distance_sum / self.lidar_distance_count

    @property
    def average_yolo_fps(self) -> float | None:
        if self.yolo_fps_count <= 0:
            return None
        return self.yolo_fps_sum / self.yolo_fps_count


def load_jsonl(path: str | Path) -> list[dict]:
    rows: list[dict] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def summarize_records(records: Iterable[dict]) -> RiskReplaySummary:
    summary = RiskReplaySummary()
    for row in records:
        summary.total_frames += 1
        status = str(row.get("status", row.get("risk_status", "UNKNOWN")))
        summary.status_counts[status] = summary.status_counts.get(status, 0) + 1
        summary.high_risk_object_count += int(row.get("high_risk_object_count", row.get("high_risk_count", 0)) or 0)
        summary.blocked_class_count += int(row.get("blocked_class_count", row.get("blocked_count", 0)) or 0)
        nearest = row.get("nearest_mm")
        if nearest is not None:
            try:
                summary.lidar_distance_sum += float(nearest)
                summary.lidar_distance_count += 1
            except Exception:
                pass
        yolo_fps = row.get("yolo_fps")
        if yolo_fps is not None:
            try:
                summary.yolo_fps_sum += float(yolo_fps)
                summary.yolo_fps_count += 1
            except Exception:
                pass
    return summary

