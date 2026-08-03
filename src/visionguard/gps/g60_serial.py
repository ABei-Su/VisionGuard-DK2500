from __future__ import annotations

import threading
import time
from pathlib import Path

from visionguard.usb.serial_device_discovery import LIDAR_VID_PID, discover_serial_devices

from .gps_filter import GpsFilter
from .nmea_parser import has_nmea, parse_nmea_sentence
from .types import GpsSample, GpsStatus

try:
    import serial
except Exception:  # pragma: no cover
    serial = None

DEFAULT_BAUDS = [9600, 38400, 115200, 230400]


class G60GpsSerialReader:
    def __init__(self, port: str = "auto", baud: str | int = "auto", protocol: str = "auto", *, lidar_port: str = "/dev/ttyUSB0", mock: bool = False, mock_path: str = "data/mock_serial/g60_gps_mock.nmea", save_raw: bool = False, raw_dir: str = "data/serial_captures") -> None:
        self.requested_port = port
        self.requested_baud = baud
        self.protocol = protocol
        self.lidar_port = str(Path(lidar_port).resolve()) if lidar_port else ""
        self.mock = mock
        self.mock_path = Path(mock_path)
        self.save_raw = save_raw
        self.raw_dir = Path(raw_dir)
        self.status = GpsStatus(port=port, baud=baud, protocol=protocol)
        self.serial = None
        self.thread: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.window_start = time.monotonic()
        self.window_samples = 0
        self.filter = GpsFilter()
        self._raw_file = None

    def start(self) -> bool:
        if self.mock:
            self.status.connected = True
            self.status.port = "mock"
            self.status.baud = "mock"
            self.status.protocol = "nmea"
            self.thread = threading.Thread(target=self._mock_loop, daemon=True)
            self.thread.start()
            return True
        if serial is None:
            self.status.error = "PYSERIAL_NOT_AVAILABLE"
            return False
        port, baud = self._auto_select() if self.requested_port == "auto" or self.requested_baud == "auto" else (self.requested_port, int(self.requested_baud))
        if not port or not baud:
            self.status.error = "GPS_NOT_FOUND"
            return False
        try:
            self.serial = serial.Serial(port, int(baud), timeout=0.08, write_timeout=0.2)
            self.status.connected = True
            self.status.port = port
            self.status.baud = int(baud)
            self.status.protocol = "nmea"
            if self.save_raw:
                self.raw_dir.mkdir(parents=True, exist_ok=True)
                self._raw_file = (self.raw_dir / f"g60_live_{time.strftime('%Y%m%d_%H%M%S')}.txt").open("a", encoding="utf-8")
            self.thread = threading.Thread(target=self._read_loop, daemon=True)
            self.thread.start()
            return True
        except Exception as exc:
            self.status.error = str(exc)
            self.close()
            return False

    def get_status(self) -> GpsStatus:
        with self.lock:
            sample = self.status.last_sample
            if sample and time.time() - sample.timestamp > 3.0:
                self.status.connected = False
                if not self.status.error:
                    self.status.error = "GPS_TIMEOUT"
            return GpsStatus(
                connected=self.status.connected,
                port=self.status.port,
                by_id=self.status.by_id,
                baud=self.status.baud,
                protocol=self.status.protocol,
                fps=self.status.fps,
                samples=self.status.samples,
                last_sample=self.status.last_sample,
                fix_valid=self.status.fix_valid,
                satellites=self.status.satellites,
                error=self.status.error,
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

    def _auto_select(self) -> tuple[str | None, int | None]:
        ports = [self.requested_port] if self.requested_port != "auto" else [d.device for d in discover_serial_devices() if d.vid_pid.lower() != LIDAR_VID_PID and Path(d.device).resolve() != Path(self.lidar_port)]
        bauds = [int(self.requested_baud)] if self.requested_baud != "auto" else DEFAULT_BAUDS
        for port in ports:
            for baud in bauds:
                raw = read_serial_sample(port, baud, seconds=1.5)
                if has_nmea(raw):
                    return port, baud
        return None, None

    def _read_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                raw = self.serial.readline() if self.serial is not None else b""
                if not raw:
                    continue
                line = raw.decode("ascii", errors="ignore").strip()
                if self._raw_file is not None and line:
                    self._raw_file.write(line + "\n")
                sample = parse_nmea_sentence(line, self.status.port)
                if sample:
                    self._accept_sample(sample)
            except Exception as exc:
                with self.lock:
                    self.status.connected = False
                    self.status.error = str(exc)
                time.sleep(0.2)

    def _accept_sample(self, sample: GpsSample) -> None:
        sample = self.filter.update(sample) or sample
        with self.lock:
            self.status.last_sample = sample
            self.status.samples += 1
            self.status.fix_valid = bool(sample.fix_valid)
            self.status.satellites = sample.satellites
            self.status.connected = True
            self.status.error = "" if sample.fix_valid else "GPS_CONNECTED_NO_FIX"
            self.window_samples += 1
            now = time.monotonic()
            if now - self.window_start >= 1.0:
                self.status.fps = self.window_samples / max(1e-6, now - self.window_start)
                self.window_samples = 0
                self.window_start = now

    def _mock_loop(self) -> None:
        while not self.stop_event.is_set():
            lines = self.mock_path.read_text(encoding="utf-8").splitlines() if self.mock_path.exists() else []
            if not lines:
                lines = ["$GNRMC,035947.00,A,3123.1234,N,12128.5678,E,5.4,82.0,020626,,,A*00"]
            for line in lines:
                if self.stop_event.is_set():
                    break
                sample = parse_nmea_sentence(line, "mock")
                if sample:
                    self._accept_sample(sample)
                time.sleep(0.2)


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
