from __future__ import annotations

import logging
import struct
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import serial
except Exception:  # pragma: no cover
    serial = None

LOGGER = logging.getLogger(__name__)

DEFAULT_H30_YIS_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"
DEFAULT_H30_YIS_BAUD = 460800
YIS_HEADER = b"\x59\x53"
MAX_PAYLOAD_LEN = 240
SCALE_1E6 = 1e-6

DATA_ID_NAMES = {
    0x10: "accel",
    0x20: "gyro",
    0x30: "mag_normalized",
    0x31: "mag",
    0x40: "euler_raw",
    0x41: "quaternion",
}


@dataclass
class H30UnknownTlv:
    data_id: int
    length: int
    raw_hex: str


@dataclass
class H30YisFrame:
    timestamp: float
    frame_id: int
    payload_len: int
    checksum_expected: int
    checksum_calculated: int
    checksum_ok: bool
    checksum_method: str
    raw: bytes = field(repr=False)
    accel: tuple[float, float, float] | None = None
    gyro: tuple[float, float, float] | None = None
    mag_normalized: tuple[float, float, float] | None = None
    mag: tuple[float, float, float] | None = None
    euler_raw: tuple[float, float, float] | None = None
    quaternion: tuple[float, float, float, float] | None = None
    unknown_ids: list[int] = field(default_factory=list)
    unknown_tlvs: list[H30UnknownTlv] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def raw_preview(self, max_bytes: int = 48) -> str:
        return self.raw[:max_bytes].hex(" ")

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "frame_id": self.frame_id,
            "payload_len": self.payload_len,
            "checksum_expected": self.checksum_expected,
            "checksum_calculated": self.checksum_calculated,
            "checksum_ok": self.checksum_ok,
            "checksum_method": self.checksum_method,
            "accel": self.accel,
            "gyro": self.gyro,
            "mag_normalized": self.mag_normalized,
            "mag": self.mag,
            "euler_raw": self.euler_raw,
            "quaternion": self.quaternion,
            "unknown_ids": [f"0x{x:02X}" for x in self.unknown_ids],
            "unknown_tlvs": [tlv.__dict__ for tlv in self.unknown_tlvs],
            "warnings": self.warnings,
        }


@dataclass
class H30YisStats:
    bytes_seen: int = 0
    header_seen: int = 0
    frames_seen: int = 0
    frames_parsed: int = 0
    valid_frames: int = 0
    invalid_checksum_frames: int = 0
    checksum_ok_count: int = 0
    checksum_fail_count: int = 0
    raw_accel_count: int = 0
    raw_gyro_count: int = 0
    raw_euler_count: int = 0
    raw_quaternion_count: int = 0
    valid_accel_count: int = 0
    valid_gyro_count: int = 0
    valid_euler_count: int = 0
    valid_quaternion_count: int = 0
    resync_drop_bytes: int = 0
    truncated_waits: int = 0

    def update(self, frame: H30YisFrame) -> None:
        self.frames_seen += 1
        self.frames_parsed += 1
        has_accel = frame.accel is not None
        has_gyro = frame.gyro is not None
        has_euler = frame.euler_raw is not None
        has_quaternion = frame.quaternion is not None
        if has_accel:
            self.raw_accel_count += 1
        if has_gyro:
            self.raw_gyro_count += 1
        if has_euler:
            self.raw_euler_count += 1
        if has_quaternion:
            self.raw_quaternion_count += 1
        if frame.checksum_ok:
            self.valid_frames += 1
            self.checksum_ok_count += 1
            if has_accel:
                self.valid_accel_count += 1
            if has_gyro:
                self.valid_gyro_count += 1
            if has_euler:
                self.valid_euler_count += 1
            if has_quaternion:
                self.valid_quaternion_count += 1
        else:
            self.invalid_checksum_frames += 1
            self.checksum_fail_count += 1

    def to_dict(self) -> dict[str, int]:
        return self.__dict__.copy()


class H30YisParser:
    """Streaming parser for H30 / Yesense YIS frames.

    The parser is byte-stream oriented: callers can feed arbitrary chunks and it
    will resynchronize on the 0x59 0x53 frame header.
    """

    def __init__(self, max_payload_len: int = MAX_PAYLOAD_LEN) -> None:
        self.buffer = bytearray()
        self.max_payload_len = int(max_payload_len)
        self.stats = H30YisStats()

    def feed(self, data: bytes | bytearray) -> list[H30YisFrame]:
        if not data:
            return []
        self.stats.bytes_seen += len(data)
        self.buffer.extend(data)
        frames: list[H30YisFrame] = []
        while True:
            header_idx = self.buffer.find(YIS_HEADER)
            if header_idx < 0:
                keep = self.buffer[-1:] if self.buffer.endswith(YIS_HEADER[:1]) else bytearray()
                self.stats.resync_drop_bytes += max(0, len(self.buffer) - len(keep))
                self.buffer = bytearray(keep)
                break
            if header_idx > 0:
                self.stats.resync_drop_bytes += header_idx
                del self.buffer[:header_idx]
            if len(self.buffer) < 5:
                self.stats.truncated_waits += 1
                break
            payload_len = self.buffer[4]
            if payload_len > self.max_payload_len:
                LOGGER.warning("H30 YIS invalid payload_len=%d; resync", payload_len)
                del self.buffer[0]
                continue
            total_len = 2 + 2 + 1 + payload_len + 2
            if len(self.buffer) < total_len:
                self.stats.truncated_waits += 1
                break
            raw = bytes(self.buffer[:total_len])
            del self.buffer[:total_len]
            self.stats.header_seen += 1
            frame = parse_yis_frame(raw)
            self.stats.update(frame)
            if not frame.checksum_ok:
                LOGGER.warning(
                    "H30 YIS checksum failed frame_id=%d expected=0x%04X calculated=0x%04X method=%s",
                    frame.frame_id,
                    frame.checksum_expected,
                    frame.checksum_calculated,
                    frame.checksum_method,
                )
            frames.append(frame)
        return frames


def parse_yis_frame(raw: bytes) -> H30YisFrame:
    if len(raw) < 7 or raw[:2] != YIS_HEADER:
        raise ValueError("not an H30 YIS frame")
    frame_id = int.from_bytes(raw[2:4], "little", signed=False)
    payload_len = raw[4]
    total_len = 2 + 2 + 1 + payload_len + 2
    if len(raw) != total_len:
        raise ValueError(f"bad H30 YIS frame length: got {len(raw)} expected {total_len}")
    payload = raw[5 : 5 + payload_len]
    checksum_bytes = raw[5 + payload_len : total_len]
    checksum_expected_le = int.from_bytes(checksum_bytes, "little", signed=False)
    checksum_expected_be = int.from_bytes(checksum_bytes, "big", signed=False)
    checksum_ok, checksum_value, checksum_method = verify_checksum(raw[:-2], checksum_expected_le, checksum_expected_be)
    frame = H30YisFrame(
        timestamp=time.time(),
        frame_id=frame_id,
        payload_len=payload_len,
        checksum_expected=checksum_expected_le,
        checksum_calculated=checksum_value,
        checksum_ok=checksum_ok,
        checksum_method=checksum_method,
        raw=raw,
    )
    _parse_payload(payload, frame)
    return frame


def verify_checksum(frame_without_checksum: bytes, expected_le: int, expected_be: int | None = None) -> tuple[bool, int, str]:
    candidates = _checksum_candidates(frame_without_checksum)
    expected_be = expected_le if expected_be is None else expected_be
    for name, value in candidates.items():
        if value == expected_le:
            return True, value, name + ":le"
        if value == expected_be:
            return True, value, name + ":be"
    fallback = candidates["sum16_all"]
    return False, fallback, "unmatched(sum16_all)"


def _checksum_candidates(frame_without_checksum: bytes) -> dict[str, int]:
    return {
        "sum16_all": sum(frame_without_checksum) & 0xFFFF,
        "sum16_no_header": sum(frame_without_checksum[2:]) & 0xFFFF,
        "crc16_modbus_all": _crc16_modbus(frame_without_checksum),
        "crc16_modbus_no_header": _crc16_modbus(frame_without_checksum[2:]),
        "crc16_ccitt_false_all": _crc16_ccitt_false(frame_without_checksum),
        "crc16_ccitt_false_no_header": _crc16_ccitt_false(frame_without_checksum[2:]),
        "fletcher16_all": _fletcher16(frame_without_checksum),
        "fletcher16_no_header": _fletcher16(frame_without_checksum[2:]),
    }



def _fletcher16(data: bytes) -> int:
    sum1 = 0
    sum2 = 0
    for byte in data:
        sum1 = (sum1 + byte) & 0xFF
        sum2 = (sum2 + sum1) & 0xFF
    return ((sum2 << 8) | sum1) & 0xFFFF

def _crc16_modbus(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
            crc &= 0xFFFF
    return crc


def _crc16_ccitt_false(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def _parse_payload(payload: bytes, frame: H30YisFrame) -> None:
    idx = 0
    while idx < len(payload):
        if idx + 2 > len(payload):
            frame.warnings.append(f"trailing_payload_byte:{payload[idx:].hex()}")
            break
        data_id = payload[idx]
        length = payload[idx + 1]
        idx += 2
        if idx + length > len(payload):
            frame.warnings.append(f"truncated_tlv:id=0x{data_id:02X}:len={length}:remain={len(payload)-idx}")
            break
        data = payload[idx : idx + length]
        idx += length
        _parse_tlv(data_id, length, data, frame)


def _parse_tlv(data_id: int, length: int, data: bytes, frame: H30YisFrame) -> None:
    if data_id == 0x10 and length == 12:
        frame.accel = _vec3_i32(data)
        return
    if data_id == 0x20 and length == 12:
        frame.gyro = _vec3_i32(data)
        return
    if data_id == 0x30 and length == 12:
        frame.mag_normalized = _vec3_i32(data)
        return
    if data_id == 0x31 and length == 12:
        frame.mag = _vec3_i32(data)
        return
    if data_id == 0x40 and length == 12:
        frame.euler_raw = _vec3_i32(data)
        return
    if data_id == 0x41 and length == 16:
        frame.quaternion = tuple(v * SCALE_1E6 for v in struct.unpack("<iiii", data))  # type: ignore[assignment]
        return
    name = DATA_ID_NAMES.get(data_id)
    if name:
        frame.warnings.append(f"unexpected_len:{name}:id=0x{data_id:02X}:len={length}")
    frame.unknown_ids.append(data_id)
    frame.unknown_tlvs.append(H30UnknownTlv(data_id=data_id, length=length, raw_hex=data.hex()))


def _vec3_i32(data: bytes) -> tuple[float, float, float]:
    x, y, z = struct.unpack("<iii", data)
    return (x * SCALE_1E6, y * SCALE_1E6, z * SCALE_1E6)


class H30YisSerialReader:
    """Small blocking serial reader for independent H30 bring-up tests."""

    def __init__(self, port: str = DEFAULT_H30_YIS_PORT, baud: int = DEFAULT_H30_YIS_BAUD, timeout: float = 0.1) -> None:
        self.port = port
        self.baud = int(baud)
        self.timeout = float(timeout)
        self.serial = None
        self.parser = H30YisParser()

    def open(self) -> None:
        if serial is None:
            raise RuntimeError("pyserial is not available")
        self.serial = serial.Serial(self.port, self.baud, timeout=self.timeout, write_timeout=0)
        self.reset_input_buffer()

    def reset_input_buffer(self) -> None:
        if self.serial is not None:
            try:
                self.serial.reset_input_buffer()
            except Exception:
                pass
        self.parser = H30YisParser()

    def read_frames(self, frames: int, timeout_s: float, chunk_size: int = 512) -> list[H30YisFrame]:
        if self.serial is None:
            self.open()
        out: list[H30YisFrame] = []
        deadline = time.monotonic() + max(0.1, timeout_s)
        while len(out) < frames and time.monotonic() < deadline:
            try:
                data = self.serial.read(chunk_size) if self.serial is not None else b""
            except Exception as exc:
                raise RuntimeError(f"H30 serial read failed: {exc}") from exc
            if not data:
                continue
            out.extend(self.parser.feed(data))
        return out[:frames]

    def close(self) -> None:
        if self.serial is not None:
            try:
                self.serial.close()
            except Exception:
                pass
        self.serial = None


def build_mock_frame(frame_id: int = 1, checksum_kind: str = "sum16_all") -> bytes:
    payload = b"".join(
        [
            _tlv_i32(0x10, (10000, -20000, 9806000)),
            _tlv_i32(0x20, (1000, -2000, 3000)),
            _tlv_i32(0x40, (12500000, -1500000, 2500000)),
            bytes([0x41, 16]) + struct.pack("<iiii", 1000000, 0, 0, 0),
        ]
    )
    frame_without_checksum = YIS_HEADER + int(frame_id).to_bytes(2, "little", signed=False) + bytes([len(payload)]) + payload
    checksum = _checksum_candidates(frame_without_checksum).get(checksum_kind, sum(frame_without_checksum) & 0xFFFF)
    return frame_without_checksum + int(checksum).to_bytes(2, "little", signed=False)


def build_mock_stream(frames: int = 5) -> bytes:
    chunks: list[bytes] = []
    for idx in range(max(0, int(frames))):
        chunks.append(build_mock_frame(idx + 1))
    return b"\x00\xFFnoise" + b"".join(chunks)


def _tlv_i32(data_id: int, values: tuple[int, int, int]) -> bytes:
    return bytes([data_id, 12]) + struct.pack("<iii", *values)


def format_vector(value: tuple[float, ...] | None, digits: int = 6) -> str:
    if value is None:
        return "n/a"
    return "(" + ", ".join(f"{v:.{digits}f}" for v in value) + ")"


def resolve_port(path: str) -> str:
    if path == "auto":
        return DEFAULT_H30_YIS_PORT
    if path.startswith("/dev/serial/by-id/"):
        p = Path(path)
        if p.exists():
            try:
                return str(p.resolve())
            except Exception:
                return path
    return path
