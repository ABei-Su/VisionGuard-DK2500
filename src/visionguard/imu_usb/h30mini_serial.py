from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Iterable

from visionguard.usb.serial_device_discovery import LIDAR_VID_PID, discover_serial_devices

from .h30mini_parser_auto import detect_h30_protocol
from .parsers import parse_h30_text, parse_wit55_buffer
from .types import UsbImuSample, UsbImuStatus

try:
    import serial
except Exception:  # pragma: no cover
    serial = None

DEFAULT_BAUDS = [115200, 921600, 460800, 230400, 9600]


class H30MiniSerialReader:
    def __init__(self, port: str = "auto", baud: str | int = "auto", protocol: str = "auto", *, lidar_port: str = "/dev/ttyUSB0", mock: bool = False, mock_path: str = "data/mock_serial/h30mini_mock.jsonl", save_raw: bool = False, raw_dir: str = "data/serial_captures") -> None:
        self.requested_port = port
        self.requested_baud = baud
        self.protocol = protocol
        self.lidar_port = str(Path(lidar_port).resolve()) if lidar_port else ""
        self.mock = mock
        self.mock_path = Path(mock_path)
        self.save_raw = save_raw
        self.raw_dir = Path(raw_dir)
        self.status = UsbImuStatus(port=port, baud=baud, protocol=protocol)
        self.serial = None
        self.thread: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.window_start = time.monotonic()
        self.window_samples = 0
        self._bin_buffer = b""
        self._raw_file = None

    def start(self) -> bool:
        if self.mock:
            self.status.connected = True
            self.status.port = "mock"
            self.status.baud = "mock"
            self.status.protocol = "json"
            self.thread = threading.Thread(target=self._mock_loop, daemon=True)
            self.thread.start()
            return True
        if serial is None:
            self.status.error = "PYSERIAL_NOT_AVAILABLE"
            return False
        port, baud, protocol = self._auto_select() if self.requested_port == "auto" or self.requested_baud == "auto" or self.protocol == "auto" else (self.requested_port, int(self.requested_baud), self.protocol)
        if not port or not baud:
            self.status.error = "H30_NOT_FOUND"
            return False
        try:
            self.serial = serial.Serial(port, int(baud), timeout=0.05, write_timeout=0.2)
            self.status.connected = True
            self.status.port = port
            self.status.baud = int(baud)
            self.status.protocol = protocol or "auto"
            if self.save_raw:
                self.raw_dir.mkdir(parents=True, exist_ok=True)
                self._raw_file = (self.raw_dir / f"h30mini_live_{time.strftime('%Y%m%d_%H%M%S')}.bin").open("ab")
            self.thread = threading.Thread(target=self._read_loop, daemon=True)
            self.thread.start()
            return True
        except Exception as exc:
            self.status.error = str(exc)
            self.close()
            return False

    def get_status(self) -> UsbImuStatus:
        with self.lock:
            sample = self.status.last_sample
            if sample and time.time() - sample.timestamp > 1.8:
                self.status.connected = False
                if not self.status.error:
                    self.status.error = "IMU_TIMEOUT"
            return UsbImuStatus(
                connected=self.status.connected,
                port=self.status.port,
                by_id=self.status.by_id,
                baud=self.status.baud,
                protocol=self.status.protocol,
                fps=self.status.fps,
                samples=self.status.samples,
                last_sample=self.status.last_sample,
                error=self.status.error,
                raw_bytes=self.status.raw_bytes,
                unknown_frames=self.status.unknown_frames,
                zero_offset_yaw=self.status.zero_offset_yaw,
                zero_offset_pitch=self.status.zero_offset_pitch,
                zero_offset_roll=self.status.zero_offset_roll,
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
        if self._raw_file is not None:
            try:
                self._raw_file.close()
            except Exception:
                pass
        self.status.connected = False

    def _auto_select(self) -> tuple[str | None, int | None, str | None]:
        ports = [self.requested_port] if self.requested_port != "auto" else [d.device for d in discover_serial_devices() if d.vid_pid.lower() != LIDAR_VID_PID and Path(d.device).resolve() != Path(self.lidar_port)]
        bauds = [int(self.requested_baud)] if self.requested_baud != "auto" else DEFAULT_BAUDS
        for port in ports:
            for baud in bauds:
                raw = read_serial_sample(port, baud, seconds=1.4)
                proto = detect_h30_protocol(raw)
                if proto in {"json", "csv", "wheeltec_text", "wit55"} or proto not in {"unknown_protocol", "gps_nmea_not_imu", "unknown"}:
                    return port, baud, proto
        return None, None, None

    def _read_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                raw = self.serial.read(256) if self.serial is not None else b""
                if not raw:
                    continue
                if self._raw_file is not None:
                    self._raw_file.write(raw)
                with self.lock:
                    self.status.raw_bytes += len(raw)
                self._process_raw(raw)
            except Exception as exc:
                with self.lock:
                    self.status.connected = False
                    self.status.error = str(exc)
                time.sleep(0.2)

    def _process_raw(self, raw: bytes) -> None:
        proto = self.status.protocol
        if proto == "wit55":
            self._bin_buffer += raw
            samples, self._bin_buffer = parse_wit55_buffer(self._bin_buffer, self.status.port)
            for sample in samples:
                self._accept_sample(sample)
            return
        text = raw.decode("utf-8", errors="ignore")
        for line in text.splitlines():
            sample = parse_h30_text(line, proto, self.status.port)
            if sample:
                self._accept_sample(sample)
            elif line.strip():
                with self.lock:
                    self.status.unknown_frames += 1

    def _accept_sample(self, sample: UsbImuSample) -> None:
        with self.lock:
            self.status.last_sample = sample
            self.status.samples += 1
            self.window_samples += 1
            self.status.connected = True
            self.status.error = ""
            now = time.monotonic()
            if now - self.window_start >= 1.0:
                self.status.fps = self.window_samples / max(1e-6, now - self.window_start)
                self.window_samples = 0
                self.window_start = now

    def _mock_loop(self) -> None:
        while not self.stop_event.is_set():
            lines = self.mock_path.read_text(encoding="utf-8").splitlines() if self.mock_path.exists() else []
            if not lines:
                lines = ['{"yaw_deg":0,"pitch_deg":0,"roll_deg":0,"ax":0,"ay":0,"az":9.8,"gx":0,"gy":0,"gz":0,"status":"OK"}']
            for line in lines:
                if self.stop_event.is_set():
                    break
                sample = parse_h30_text(line, "json", "mock")
                if sample:
                    sample.source_port = "mock"
                    self._accept_sample(sample)
                time.sleep(0.05)


def read_serial_sample(port: str, baud: int, seconds: float = 2.0, max_bytes: int = 4096) -> bytes:
    if serial is None:
        return b""
    try:
        with serial.Serial(port, int(baud), timeout=0.08, write_timeout=0.2) as ser:
            deadline = time.monotonic() + seconds
            chunks: list[bytes] = []
            total = 0
            while time.monotonic() < deadline and total < max_bytes:
                raw = ser.read(256)
                if raw:
                    chunks.append(raw)
                    total += len(raw)
            return b"".join(chunks)
    except Exception:
        return b""
