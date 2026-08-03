from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[3]


def sensor_topology(root: Path | str = ROOT) -> List[Dict[str, Any]]:
    root = Path(root)
    return [
        node("front_main", "Camera Front", "visual perception", "/dev/video0"),
        node("rear_left", "Camera Left", "rear visual context", "/dev/video2"),
        node("rear_right", "Camera Right", "rear visual context", "/dev/video4"),
        node("lidar", "T-MINI PLUS LiDAR", "proximity / sector risk", "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"),
        node("h30", "H30 IMU", "pose stability display", "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"),
        node("g60", "G60 GNSS", "outdoor context display", "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"),
        node("voice_usb", "AI Voice USB", "read-only protocol probe", "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"),
        node("yolo", "YOLO/OpenVINO", "object perception status", "models/yolov8n_openvino_model/yolov8n.xml"),
    ]


def node(key: str, title: str, role: str, path: str) -> Dict[str, Any]:
    return {
        "key": key,
        "title": title,
        "role": role,
        "path": path,
        "present": Path(path).exists() if path.startswith("/") else Path(path).exists(),
        "status": "PRESENT" if (Path(path).exists() if path.startswith("/") else Path(path).exists()) else "UNKNOWN",
    }

