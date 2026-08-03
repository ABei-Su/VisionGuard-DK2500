from __future__ import annotations

import glob
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .device_roles import DeviceRole, RoleInference

try:
    from serial.tools import list_ports
except Exception:  # pragma: no cover
    list_ports = None

LIDAR_VID_PID = "10c4:ea60"
CH340_VID_PID = "1a86:7523"


@dataclass
class SerialDeviceInfo:
    device: str
    by_id: str = ""
    description: str = ""
    hwid: str = ""
    vid: int | None = None
    pid: int | None = None
    manufacturer: str = ""
    product: str = ""
    serial_number: str = ""
    location: str = ""

    @property
    def vid_pid(self) -> str:
        if self.vid is None or self.pid is None:
            return ""
        try:
            return f"{int(self.vid):04x}:{int(self.pid):04x}"
        except Exception:
            return ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["vid_pid"] = self.vid_pid
        return data


def discover_serial_devices() -> list[SerialDeviceInfo]:
    by_id = _by_id_map()
    rows: list[SerialDeviceInfo] = []
    seen: set[str] = set()
    if list_ports is not None:
        for port in list_ports.comports():
            device = str(getattr(port, "device", "") or "")
            if not _is_usb_serial_path(device) or device in seen:
                continue
            seen.add(device)
            rows.append(
                SerialDeviceInfo(
                    device=device,
                    by_id=by_id.get(_resolve(device), ""),
                    description=str(getattr(port, "description", "") or ""),
                    hwid=str(getattr(port, "hwid", "") or ""),
                    vid=getattr(port, "vid", None),
                    pid=getattr(port, "pid", None),
                    manufacturer=str(getattr(port, "manufacturer", "") or ""),
                    product=str(getattr(port, "product", "") or ""),
                    serial_number=str(getattr(port, "serial_number", "") or ""),
                    location=_extract_location(str(getattr(port, "hwid", "") or "")),
                )
            )
    for pattern in ("/dev/ttyUSB*", "/dev/ttyACM*"):
        for device in glob.glob(pattern):
            if device in seen:
                continue
            seen.add(device)
            rows.append(SerialDeviceInfo(device=device, by_id=by_id.get(_resolve(device), "")))
    rows.sort(key=lambda item: item.device)
    return rows


def infer_device_roles(devices: list[SerialDeviceInfo]) -> list[RoleInference]:
    roles: list[RoleInference] = []
    for dev in devices:
        text = f"{dev.description} {dev.hwid} {dev.manufacturer} {dev.product} {dev.by_id}".lower()
        vid_pid = dev.vid_pid.lower()
        if vid_pid == LIDAR_VID_PID or "cp2102" in text or "silicon_labs" in text or "silicon labs" in text:
            roles.append(_role(dev, DeviceRole.LIDAR, 0.98, "Silicon Labs CP210x LiDAR signature"))
        elif "esp32_bno080" in text or "esp32" in text:
            roles.append(_role(dev, DeviceRole.ESP32_LEGACY_IMU, 0.80, "ESP32 text signature; confirm with PING"))
        elif "gps" in text or "gnss" in text or "g60" in text:
            roles.append(_role(dev, DeviceRole.USB_GPS_G60, 0.55, "GPS/GNSS descriptor; confirm by NMEA"))
        elif "h30" in text or "imu" in text or "wheeltec" in text or "wit" in text:
            roles.append(_role(dev, DeviceRole.USB_IMU_H30, 0.55, "IMU descriptor; confirm by attitude parser"))
        elif vid_pid == CH340_VID_PID:
            hub_hint = "." in dev.location if dev.location else False
            reason = "CH340 USB serial; could be H30/G60/voice/legacy ESP32, requires read-only protocol inference"
            role = DeviceRole.VOICE_MODULE if hub_hint else DeviceRole.UNKNOWN_SERIAL
            conf = 0.35 if hub_hint else 0.25
            roles.append(_role(dev, role, conf, reason))
        else:
            roles.append(_role(dev, DeviceRole.UNKNOWN_SERIAL, 0.10, "unknown USB serial; no role assigned"))
    return roles


def write_role_reports(path_json: str | Path, path_md: str | Path, devices: list[SerialDeviceInfo], roles: list[RoleInference], extra: dict[str, Any] | None = None) -> None:
    payload = {
        "devices": [d.to_dict() for d in devices],
        "roles": [r.to_dict() for r in roles],
        "extra": extra or {},
    }
    path_json = Path(path_json)
    path_md = Path(path_md)
    path_json.parent.mkdir(parents=True, exist_ok=True)
    path_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# RC4 USB Device Roles", "", "Role inference is non-destructive. H30/G60 roles require protocol confirmation after hardware arrives.", "", "## Serial Devices", ""]
    for dev in devices:
        lines.append(f"- `{dev.device}` by_id=`{dev.by_id or 'n/a'}` vid_pid=`{dev.vid_pid or 'n/a'}` desc=`{dev.description or 'n/a'}` location=`{dev.location or 'n/a'}`")
    lines += ["", "## Role Inference", ""]
    for role in roles:
        lines.append(f"- `{role.device}` -> **{role.role.value}** confidence={role.confidence:.2f} reason={role.reason}")
    path_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _role(dev: SerialDeviceInfo, role: DeviceRole, confidence: float, reason: str) -> RoleInference:
    return RoleInference(
        device=dev.device,
        role=role,
        confidence=confidence,
        reason=reason,
        by_id=dev.by_id,
        vid_pid=dev.vid_pid,
        description=dev.description,
        location=dev.location,
    )


def _by_id_map() -> dict[str, str]:
    rows: dict[str, str] = {}
    base = Path("/dev/serial/by-id")
    if not base.exists():
        return rows
    for link in base.iterdir():
        try:
            rows[_resolve(str(link))] = str(link)
        except Exception:
            continue
    return rows


def _is_usb_serial_path(device: str) -> bool:
    return device.startswith("/dev/ttyUSB") or device.startswith("/dev/ttyACM") or "/dev/serial/by-id" in device


def _resolve(path: str) -> str:
    try:
        return str(Path(path).resolve())
    except Exception:
        return path


def _extract_location(hwid: str) -> str:
    for part in hwid.split():
        if part.startswith("LOCATION="):
            return part.split("=", 1)[1]
    return ""
