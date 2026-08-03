from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any


class DeviceRole(str, Enum):
    LIDAR = "LIDAR"
    USB_IMU_H30 = "USB_IMU_H30"
    USB_GPS_G60 = "USB_GPS_G60"
    VOICE_MODULE = "VOICE_MODULE"
    ESP32_LEGACY_IMU = "ESP32_LEGACY_IMU"
    UNKNOWN_SERIAL = "UNKNOWN_SERIAL"


@dataclass
class RoleInference:
    device: str
    role: DeviceRole
    confidence: float = 0.0
    reason: str = ""
    by_id: str = ""
    vid_pid: str = ""
    description: str = ""
    location: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["role"] = self.role.value
        return data
