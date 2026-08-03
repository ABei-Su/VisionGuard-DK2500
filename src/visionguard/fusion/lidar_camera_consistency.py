from __future__ import annotations


CAMERA_SECTORS = {
    "front": {"FRONT"},
    "left": {"LEFT", "BACK"},
    "right": {"RIGHT", "BACK"},
}


def is_lidar_camera_consistent(camera_key: str, active_sector: str | None, distance_mm: float | None, warn_mm: float) -> bool:
    if active_sector is None or distance_mm is None:
        return False
    return active_sector in CAMERA_SECTORS.get(camera_key, set()) and float(distance_mm) <= float(warn_mm)

