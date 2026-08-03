from __future__ import annotations

SESSION_SCHEMA_VERSION = "visionguard_rc9_dataset_v1"

FRAME_FIELDS = [
    "timestamp",
    "frame_id",
    "camera",
    "image_path",
    "width",
    "height",
    "saved",
    "camera_age_ms",
]

SENSOR_FIELDS = [
    "timestamp",
    "lidar_nearest_mm",
    "lidar_front_mm",
    "lidar_left_mm",
    "lidar_right_mm",
    "lidar_back_mm",
    "h30_valid",
    "h30_pitch_deg",
    "h30_roll_deg",
    "h30_yaw_deg",
    "g60_status",
    "g60_fix_valid",
    "g60_satellites",
    "g60_antenna_status",
    "base_risk",
    "final_risk",
    "risk_sources",
]

DETECTION_FIELDS = [
    "timestamp",
    "frame_id",
    "camera",
    "image_path",
    "class_id",
    "class_name",
    "confidence",
    "x1",
    "y1",
    "x2",
    "y2",
    "pseudo_label_source",
    "yolo_device",
    "yolo_latency_ms",
]


def session_json_template(session_id: str, note: str = "") -> dict:
    return {
        "schema_version": SESSION_SCHEMA_VERSION,
        "session_id": session_id,
        "note": note,
        "labels_are_pseudo": False,
        "manual_ground_truth": False,
        "custom_model_trained": "NO",
        "map_precision_recall_verified": "NO",
    }
