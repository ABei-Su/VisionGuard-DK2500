from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class VoiceUsbStatus:
    connected: bool = False
    device_path: str = ""
    usb_id: str = ""
    interface_type: str = "unknown"
    protocol: str = "unknown"
    note: str = ""
    location_hint: str = ""
    on_usb_hub: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
