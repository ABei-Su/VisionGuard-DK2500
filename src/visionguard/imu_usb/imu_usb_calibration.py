from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_OFFSET_PATH = Path("configs/h30mini_usb_imu_offset.json")


@dataclass
class UsbImuOffset:
    yaw_deg: float = 0.0
    pitch_deg: float = 0.0
    roll_deg: float = 0.0


def load_usb_imu_offset(path: str | Path = DEFAULT_OFFSET_PATH) -> UsbImuOffset:
    p = Path(path)
    if not p.exists():
        return UsbImuOffset()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return UsbImuOffset(float(data.get("yaw_deg", 0.0)), float(data.get("pitch_deg", 0.0)), float(data.get("roll_deg", 0.0)))
    except Exception:
        return UsbImuOffset()


def save_usb_imu_offset(offset: UsbImuOffset, path: str | Path = DEFAULT_OFFSET_PATH) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(asdict(offset), indent=2), encoding="utf-8")
