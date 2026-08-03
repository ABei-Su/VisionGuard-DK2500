from __future__ import annotations

from typing import Any
import logging
import math
import time

from visionguard.config import SerialSettings
from visionguard.types import TofData


LOGGER = logging.getLogger(__name__)


class SDAMToF:
    def __init__(self, config: dict[str, Any], mock: bool | None = None) -> None:
        self.config = config
        self.mode = str(config.get("mode", "mock" if mock else "real")).lower()
        self.mock = bool(mock if mock is not None else self.mode == "mock")
        self.settings = SerialSettings.from_dict(config)
        self.header = int(config.get("frame_header", 0xA5))
        self.serial: Any | None = None
        self.buffer = bytearray()
        self.start_s = time.time()
        self.streaming = False

    def open(self) -> None:
        if self.mock:
            LOGGER.info("SDAM ToF opened in mock mode")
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
            LOGGER.info("SDAM ToF serial opened on %s", self.settings.port)
        except Exception as exc:
            LOGGER.warning("SDAM ToF serial unavailable on %s: %s; returning invalid readings", self.settings.port, exc)
            self.serial = None

    def start_stream(self) -> None:
        self.streaming = True
        if self.serial is not None:
            LOGGER.info("SDAM ToF stream start requested; protocol command TBD")

    def stop_stream(self) -> None:
        self.streaming = False
        if self.serial is not None:
            LOGGER.info("SDAM ToF stream stop requested; protocol command TBD")

    def read(self) -> TofData:
        if self.mock:
            return self._mock_reading()
        if self.serial is None:
            self.open()
        if self.serial is None:
            return TofData(time.time(), None, None, None, False)
        try:
            chunk = self.serial.read(128)
        except Exception as exc:
            LOGGER.warning("SDAM ToF serial read failed: %s", exc)
            return TofData(time.time(), None, None, None, False)
        if chunk:
            self.buffer.extend(chunk)
        frame = self._next_frame()
        return self.parse_frame(frame) if frame else TofData(time.time(), None, None, None, False)

    def parse_frame(self, frame: bytes) -> TofData:
        return parse_frame(frame, self.header)

    def close(self) -> None:
        self.stop_stream()
        if self.serial is not None:
            self.serial.close()
            self.serial = None

    def release(self) -> None:
        self.close()

    def _mock_reading(self) -> TofData:
        t = time.time() - self.start_s
        phase = int(t // 6) % 3
        if phase == 0:
            distance = 8.0 - 7.5 * ((t % 6) / 6.0)
        elif phase == 1:
            distance = 0.5 + 7.5 * ((t % 6) / 6.0)
        else:
            distance = 2.8 + 1.0 * math.sin(t * 1.5)
            if 2.6 < (t % 6) < 3.4:
                distance = 0.7
        distance = max(0.5, min(8.0, distance))
        strength = int(600 + 350 * math.sin(t * 1.7) + max(0.0, 8.0 - distance) * 120)
        return TofData(time.time(), distance, int(distance * 1000), max(0, strength), True)

    def _next_frame(self) -> bytes | None:
        while self.buffer and self.buffer[0] != self.header:
            del self.buffer[0]
        if len(self.buffer) < 5:
            return None
        payload_len = self.buffer[1]
        frame_len = 1 + 1 + payload_len + 2
        if payload_len <= 0 or frame_len > 128:
            del self.buffer[0]
            return None
        if len(self.buffer) < frame_len:
            return None
        frame = bytes(self.buffer[:frame_len])
        del self.buffer[:frame_len]
        expected = int.from_bytes(frame[-2:], "little")
        actual = crc16_modbus(frame[:-2])
        if expected != actual:
            LOGGER.debug("SDAM CRC mismatch expected=0x%04X actual=0x%04X", expected, actual)
            return None
        return frame


def parse_frame(frame: bytes, header: int = 0xA5) -> TofData:
    if len(frame) < 7 or frame[0] != header:
        return TofData(time.time(), None, None, None, False)
    payload = frame[2:-2]
    if len(payload) < 2:
        return TofData(time.time(), None, None, None, False)
    distance_mm = int.from_bytes(payload[:2], "little", signed=False)
    strength = int.from_bytes(payload[2:4], "little", signed=False) if len(payload) >= 4 else None
    return TofData(time.time(), distance_mm / 1000.0, distance_mm, strength, True)


def parse_distance_frame(frame: bytes) -> TofData:
    return parse_frame(frame)


def crc16_modbus(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


def _import_serial() -> Any:
    try:
        import serial
    except ImportError as exc:
        raise RuntimeError("pyserial is required for SDAM ToF real mode") from exc
    return serial
