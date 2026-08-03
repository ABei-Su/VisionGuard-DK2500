from __future__ import annotations

from typing import Any
import logging
import time

from visionguard.config import SerialSettings
from visionguard.types import RadarData


LOGGER = logging.getLogger(__name__)
DATA_HEADER = b"\xF4\xF3\xF2\xF1"
DATA_TAIL = b"\xF8\xF7\xF6\xF5"


class LD2410B:
    def __init__(self, config: dict[str, Any], mock: bool | None = None) -> None:
        self.config = config
        self.mode = str(config.get("mode", "mock" if mock else "real")).lower()
        self.mock = bool(mock if mock is not None else self.mode == "mock")
        self.settings = SerialSettings.from_dict(config)
        self.serial: Any | None = None
        self.buffer = bytearray()
        self.start_s = time.time()

    def open(self) -> None:
        if self.mock:
            LOGGER.info("LD2410B opened in mock mode")
            return
        try:
            serial_mod = _import_serial()
            self.serial = serial_mod.Serial(
                port=self.settings.port,
                baudrate=self.settings.baudrate,
                bytesize=self.settings.bytesize,
                parity=self.settings.parity,
                stopbits=self.settings.stopbits,
                timeout=self.settings.timeout_s,
            )
            LOGGER.info("LD2410B serial opened on %s", self.settings.port)
        except Exception as exc:
            LOGGER.warning("LD2410B serial unavailable on %s: %s; returning no-target data", self.settings.port, exc)
            self.serial = None

    def read(self) -> RadarData:
        if self.mock:
            return self._mock_reading()
        if self.serial is None:
            self.open()
        if self.serial is None:
            return empty_radar()
        try:
            chunk = self.serial.read(256)
        except Exception as exc:
            LOGGER.warning("LD2410B read failed: %s", exc)
            return empty_radar()
        if chunk:
            self.buffer.extend(chunk)
        frame = self._next_data_frame()
        return parse_ld2410b_frame(frame) if frame else empty_radar()

    def close(self) -> None:
        if self.serial is not None:
            self.serial.close()
            self.serial = None

    def release(self) -> None:
        self.close()

    def _mock_reading(self) -> RadarData:
        t = time.time() - self.start_s
        phase = int(t // 5) % 4
        if phase == 0:
            return empty_radar()
        if phase == 1:
            return RadarData(time.time(), True, False, True, None, 2.6, 0, 42)
        if phase == 2:
            distance = max(0.8, 5.0 - (t % 5) * 0.8)
            return RadarData(time.time(), True, True, False, distance, None, 70, 0)
        distance = 1.4 + 0.4 * (1.0 - ((t % 5) / 5.0))
        return RadarData(time.time(), True, True, True, distance, 2.8, 85, 35)

    def _next_data_frame(self) -> bytes | None:
        start = self.buffer.find(DATA_HEADER)
        if start < 0:
            if len(self.buffer) > 4096:
                self.buffer.clear()
            return None
        if start:
            del self.buffer[:start]
        tail = self.buffer.find(DATA_TAIL, len(DATA_HEADER))
        if tail < 0:
            return None
        end = tail + len(DATA_TAIL)
        frame = bytes(self.buffer[:end])
        del self.buffer[:end]
        return frame


def empty_radar() -> RadarData:
    return RadarData(time.time(), False, False, False, None, None, 0, 0)


def parse_ld2410b_frame(frame: bytes) -> RadarData:
    if not frame.startswith(DATA_HEADER) or not frame.endswith(DATA_TAIL):
        return empty_radar()
    payload = frame[len(DATA_HEADER) : -len(DATA_TAIL)]
    if len(payload) < 9:
        return empty_radar()
    target_state = payload[2]
    moving_distance_cm = int.from_bytes(payload[3:5], "little", signed=False)
    moving_energy = payload[5]
    stationary_distance_cm = int.from_bytes(payload[6:8], "little", signed=False)
    stationary_energy = payload[8]
    moving = target_state in (1, 3) or moving_energy > 0
    stationary = target_state in (2, 3) or stationary_energy > 0
    return RadarData(
        timestamp=time.time(),
        human_present=moving or stationary,
        moving_target=moving,
        stationary_target=stationary,
        moving_distance_m=moving_distance_cm / 100.0 if moving_distance_cm else None,
        stationary_distance_m=stationary_distance_cm / 100.0 if stationary_distance_cm else None,
        moving_energy=moving_energy,
        stationary_energy=stationary_energy,
    )


def _import_serial() -> Any:
    try:
        import serial
    except ImportError as exc:
        raise RuntimeError("pyserial is required for LD2410B real mode") from exc
    return serial
