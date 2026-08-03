from __future__ import annotations

import json
import shutil
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .rc9_calibration_model import CameraMountCheck, H30Calibration, LidarCalibration, RC9Calibration


def calibration_to_dict(calib: RC9Calibration) -> dict[str, Any]:
    return asdict(calib)


def calibration_from_dict(data: dict[str, Any]) -> RC9Calibration:
    h30 = H30Calibration(**dict(data.get("h30", {})))
    lidar = LidarCalibration(**dict(data.get("lidar", {})))
    cameras = CameraMountCheck(**dict(data.get("cameras", {})))
    return RC9Calibration(
        version=str(data.get("version", "rc9")),
        created_at_s=float(data.get("created_at_s", time.time())),
        h30=h30,
        lidar=lidar,
        cameras=cameras,
        display_only=bool(data.get("display_only", True)),
        fusion_modified=bool(data.get("fusion_modified", False)),
        raw_sensor_modified=bool(data.get("raw_sensor_modified", False)),
    )


def load_calibration(path: str | Path) -> RC9Calibration:
    p = Path(path)
    with p.open("r", encoding="utf-8") as file:
        return calibration_from_dict(json.load(file))


def save_calibration(calib: RC9Calibration, path: str | Path, backup: bool = True) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if backup and p.exists():
        backup_dir = p.parent / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        shutil.copy2(p, backup_dir / f"rc9_calibration_{stamp}.json")
    with p.open("w", encoding="utf-8") as file:
        json.dump(calibration_to_dict(calib), file, indent=2, sort_keys=True)
        file.write("\n")
    return p
