from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class NoLabelMetrics:
    frame_count: int = 0
    camera_online_count: int = 0
    lidar_valid_count: int = 0
    pseudo_label_count: int = 0
    filtered_class_count: int = 0
    stable_track_count: int = 0
    risk_status_counts: dict[str, int] = field(default_factory=dict)
    ttc_available_count: int = 0
    lidar_camera_consistency_count: int = 0
    potential_false_positive_count: int = 0
    object_flicker_count: int = 0
    blocked_class_detection_count: int = 0

    def to_dict(self) -> dict:
        data = asdict(self)
        data["camera_online_rate"] = self.camera_online_count / max(1, self.frame_count)
        data["lidar_valid_rate"] = self.lidar_valid_count / max(1, self.frame_count)
        data["track_stability_rate"] = self.stable_track_count / max(1, self.pseudo_label_count)
        data["note"] = "Ground-truth metrics require manual labels."
        return data


def summarize_no_label_records(records: list[dict]) -> NoLabelMetrics:
    metrics = NoLabelMetrics(frame_count=len(records))
    for row in records:
        if row.get("camera_online", True):
            metrics.camera_online_count += 1
        if row.get("nearest_mm") is not None:
            metrics.lidar_valid_count += 1
        metrics.pseudo_label_count += int(row.get("pseudo_label_count", 0) or 0)
        metrics.filtered_class_count += int(row.get("filtered_class_count", 0) or 0)
        metrics.stable_track_count += int(row.get("stable_track_count", 0) or 0)
        status = str(row.get("status", "UNKNOWN"))
        metrics.risk_status_counts[status] = metrics.risk_status_counts.get(status, 0) + 1
        if row.get("ttc_available"):
            metrics.ttc_available_count += 1
        if row.get("lidar_camera_consistent"):
            metrics.lidar_camera_consistency_count += 1
        if row.get("potential_false_positive"):
            metrics.potential_false_positive_count += 1
        metrics.object_flicker_count += int(row.get("object_flicker_count", 0) or 0)
        metrics.blocked_class_detection_count += int(row.get("blocked_class_count", 0) or 0)
    return metrics

