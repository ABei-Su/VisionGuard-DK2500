from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .types import ImuSample, ImuStatus

try:
    import serial
    from serial.tools import list_ports
except Exception:  # pragma: no cover
    serial = None
    list_ports = None


ESP32_PONG = "PONG,ESP32_BNO080_BRIDGE"
LIKELY_ESP32_TERMS = ("esp32", "cp210", "ch340", "ch910", "wch", "usb jtag", "usb-serial", "uart", "cdc")
LIKELY_VOICE_TERMS = ("audio", "voice", "microphone", "sound", "hid", "headset")


@dataclass
class SerialCandidate:
    device: str
    description: str = ""
    hwid: str = ""
    vid: int | None = None
    pid: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"device": self.device, "description": self.description, "hwid": self.hwid, "vid": self.vid, "pid": self.pid}


class Esp32Bno080SerialReader:
    def __init__(self, port: str = "auto", baud: int = 115200, lidar_port: str = "/dev/ttyUSB0", timeout: float = 0.05) -> None:
        self.requested_port = port
        self.baud = int(baud)
        self.lidar_port = str(Path(lidar_port).resolve()) if lidar_port else ""
        self.timeout = float(timeout)
        self.serial = None
        self.thread: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.status = ImuStatus(port=port, baud=self.baud)
        self.window_start = time.monotonic()
        self.window_samples = 0
        self.raw_lines: list[str] = []

    def start(self) -> bool:
        if serial is None:
            self.status.error = "PYSERIAL_NOT_AVAILABLE"
            return False
        port = self.requested_port
        if port == "auto":
            port = find_esp32_imu_port(self.baud, self.lidar_port)
        if not port:
            self.status.error = "ESP32_NOT_FOUND"
            self.status.connected = False
            return False
        try:
            self.serial = serial.Serial(port, self.baud, timeout=self.timeout, write_timeout=0.2)
            time.sleep(0.15)
            self.status.port = port
            self.status.connected = True
            info = self.command("INFO", read_s=0.8)
            self.status.firmware_info = _parse_info(info)
            self.status.imu_addr = str((self.status.firmware_info or {}).get("imu_addr", ""))
            self.thread = threading.Thread(target=self._read_loop, name="esp32-bno080-reader", daemon=True)
            self.thread.start()
            return True
        except Exception as exc:
            self.status.connected = False
            self.status.error = str(exc)
            self.close()
            return False

    def command(self, text: str, read_s: float = 0.5) -> list[str]:
        if self.serial is None:
            return []
        lines: list[str] = []
        try:
            self.serial.reset_input_buffer()
            self.serial.write((text.strip() + "\n").encode("utf-8"))
            self.serial.flush()
            deadline = time.monotonic() + read_s
            while time.monotonic() < deadline:
                raw = self.serial.readline()
                if not raw:
                    continue
                line = raw.decode("utf-8", errors="replace").strip()
                if line:
                    lines.append(line)
        except Exception as exc:
            self.status.error = str(exc)
            self.status.connected = False
        return lines

    def zero(self) -> bool:
        lines = self.command("ZERO", read_s=0.7)
        return any("ZERO" in line.upper() or "OK" in line.upper() for line in lines)

    def get_status(self) -> ImuStatus:
        with self.lock:
            self._update_timeout_locked()
            return ImuStatus(
                connected=self.status.connected,
                port=self.status.port,
                baud=self.status.baud,
                samples=self.status.samples,
                last_sample=self.status.last_sample,
                fps=self.status.fps,
                error=self.status.error,
                yaw_zero_offset=self.status.yaw_zero_offset,
                pitch_zero_offset=self.status.pitch_zero_offset,
                roll_zero_offset=self.status.roll_zero_offset,
                firmware_info=self.status.firmware_info,
                imu_addr=self.status.imu_addr,
            )

    def close(self) -> None:
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=0.7)
        if self.serial is not None:
            try:
                self.serial.close()
            except Exception:
                pass
        self.serial = None
        self.status.connected = False

    def _read_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                raw = self.serial.readline() if self.serial is not None else b""
                if not raw:
                    continue
                line = raw.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                with self.lock:
                    self.raw_lines.append(line)
                    self.raw_lines = self.raw_lines[-30:]
                sample = parse_imu_line(line)
                if sample is not None:
                    with self.lock:
                        self.status.last_sample = sample
                        self.status.samples += 1
                        self.window_samples += 1
                        self.status.connected = True
                        self.status.error = ""
                        if sample.status.startswith("BNO080") or sample.status.endswith("NOT_FOUND"):
                            self.status.error = sample.status
                        now = time.monotonic()
                        if now - self.window_start >= 1.0:
                            self.status.fps = self.window_samples / max(1e-6, now - self.window_start)
                            self.window_samples = 0
                            self.window_start = now
                        if sample.raw_line:
                            try:
                                data = json.loads(sample.raw_line)
                                if data.get("addr"):
                                    self.status.imu_addr = str(data.get("addr"))
                            except Exception:
                                pass
            except Exception as exc:
                with self.lock:
                    self.status.connected = False
                    self.status.error = str(exc)
                time.sleep(0.2)

    def _update_timeout_locked(self) -> None:
        sample = self.status.last_sample
        if sample and time.time() - sample.timestamp > 1.5:
            self.status.connected = False
            if not self.status.error:
                self.status.error = "IMU_TIMEOUT"


def parse_imu_line(line: str) -> ImuSample | None:
    now = time.time()
    text = line.strip()
    if not text:
        return None
    if text.startswith("{"):
        try:
            data = json.loads(text)
        except Exception:
            return None
        typ = str(data.get("type", ""))
        if typ == "imu":
            return ImuSample(
                timestamp=now,
                seq=_int_or_none(data.get("seq")),
                yaw_deg=_float_or_none(data.get("yaw_deg")),
                pitch_deg=_float_or_none(data.get("pitch_deg")),
                roll_deg=_float_or_none(data.get("roll_deg")),
                ax_mps2=_float_or_none(data.get("ax_mps2")),
                ay_mps2=_float_or_none(data.get("ay_mps2")),
                az_mps2=_float_or_none(data.get("az_mps2")),
                status=str(data.get("status", "OK")),
                raw_line=text,
            )
        if typ in {"imu_status", "status"}:
            return ImuSample(timestamp=now, status=str(data.get("status", "UNKNOWN")), raw_line=text)
    if text.startswith("IMU_STATUS"):
        parts = text.split(",")
        status = parts[1] if len(parts) > 1 else "UNKNOWN"
        return ImuSample(timestamp=now, status=status, raw_line=text)
    return None


def list_serial_candidates(lidar_port: str = "/dev/ttyUSB0") -> list[SerialCandidate]:
    if list_ports is None:
        return []
    lidar_resolved = _resolve(lidar_port)
    candidates: list[SerialCandidate] = []
    for port in list_ports.comports():
        device = getattr(port, "device", "")
        if not device:
            continue
        if not (device.startswith("/dev/ttyUSB") or device.startswith("/dev/ttyACM") or "/dev/serial/by-id" in device):
            continue
        if _resolve(device) == lidar_resolved:
            continue
        desc = str(getattr(port, "description", "") or "")
        hwid = str(getattr(port, "hwid", "") or "")
        text = f"{desc} {hwid}".lower()
        if any(term in text for term in LIKELY_VOICE_TERMS) and not any(term in text for term in LIKELY_ESP32_TERMS):
            continue
        candidates.append(SerialCandidate(device, desc, hwid, getattr(port, "vid", None), getattr(port, "pid", None)))
    return candidates


def find_esp32_imu_port(baud: int = 115200, lidar_port: str = "/dev/ttyUSB0") -> str | None:
    for candidate in list_serial_candidates(lidar_port):
        text = f"{candidate.description} {candidate.hwid}".lower()
        likely = any(term in text for term in LIKELY_ESP32_TERMS) or candidate.device.startswith("/dev/ttyACM")
        if not likely:
            continue
        response = ping_port(candidate.device, baud)
        if any(ESP32_PONG in line for line in response):
            return candidate.device
    return None


def ping_port(port: str, baud: int = 115200) -> list[str]:
    if serial is None:
        return []
    try:
        with serial.Serial(port, baud, timeout=0.08, write_timeout=0.2) as ser:
            time.sleep(0.15)
            ser.reset_input_buffer()
            ser.write(b"PING\n")
            ser.flush()
            deadline = time.monotonic() + 0.9
            lines: list[str] = []
            while time.monotonic() < deadline:
                raw = ser.readline()
                if not raw:
                    continue
                line = raw.decode("utf-8", errors="replace").strip()
                if line:
                    lines.append(line)
                    if ESP32_PONG in line:
                        break
            return lines
    except Exception:
        return []


def _parse_info(lines: list[str]) -> dict[str, Any]:
    info: dict[str, Any] = {}
    for line in lines:
        if line.startswith("{"):
            try:
                data = json.loads(line)
                if data.get("type") == "info":
                    info.update(data)
            except Exception:
                pass
        elif line.startswith("INFO"):
            for item in line.split(",")[1:]:
                if "=" in item:
                    key, value = item.split("=", 1)
                    info[key.strip()] = value.strip()
    return info


def _resolve(path: str) -> str:
    try:
        return str(Path(path).resolve())
    except Exception:
        return path


def _float_or_none(value: Any) -> float | None:
    try:
        return float(value)
    except Exception:
        return None


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value)
    except Exception:
        return None
