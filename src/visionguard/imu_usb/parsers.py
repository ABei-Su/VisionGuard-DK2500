from __future__ import annotations

import json
import re
import struct
import time
from typing import Iterable

from .types import UsbImuSample

KEY_RE = re.compile(r"(yaw|pitch|roll|ax|ay|az|accx|accy|accz|gx|gy|gz|gyrox|gyroy|gyroz|mx|my|mz|magx|magy|magz|temp|temperature)\s*[:=]\s*(-?\d+(?:\.\d+)?)", re.I)
NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")


def parse_h30_text(line: str, protocol: str = "auto", source_port: str = "") -> UsbImuSample | None:
    text = line.strip()
    if not text:
        return None
    if text.startswith("$"):
        return None
    if text.startswith("{"):
        sample = _parse_json(text, source_port)
        if sample:
            return sample
    sample = _parse_key_value(text, protocol, source_port)
    if sample:
        return sample
    sample = _parse_csv(text, source_port)
    if sample:
        return sample
    return None


def parse_wit55_buffer(buffer: bytes, source_port: str = "") -> tuple[list[UsbImuSample], bytes]:
    samples: list[UsbImuSample] = []
    idx = 0
    state: dict[str, float] = {}
    while idx + 11 <= len(buffer):
        if buffer[idx] != 0x55:
            idx += 1
            continue
        frame = buffer[idx : idx + 11]
        if (sum(frame[:10]) & 0xFF) != frame[10]:
            idx += 1
            continue
        typ = frame[1]
        vals = struct.unpack("<hhhh", frame[2:10])
        if typ == 0x51:
            state["accel_x_mps2"] = vals[0] / 32768.0 * 16.0 * 9.80665
            state["accel_y_mps2"] = vals[1] / 32768.0 * 16.0 * 9.80665
            state["accel_z_mps2"] = vals[2] / 32768.0 * 16.0 * 9.80665
            state["temperature_c"] = vals[3] / 100.0
        elif typ == 0x52:
            state["gyro_x_dps"] = vals[0] / 32768.0 * 2000.0
            state["gyro_y_dps"] = vals[1] / 32768.0 * 2000.0
            state["gyro_z_dps"] = vals[2] / 32768.0 * 2000.0
            state["temperature_c"] = vals[3] / 100.0
        elif typ == 0x53:
            state["roll_deg"] = vals[0] / 32768.0 * 180.0
            state["pitch_deg"] = vals[1] / 32768.0 * 180.0
            state["yaw_deg"] = vals[2] / 32768.0 * 180.0
            state["temperature_c"] = vals[3] / 100.0
            samples.append(UsbImuSample(timestamp=time.time(), protocol="wit55", source_port=source_port, status="OK", raw=frame.hex(), **state))
        idx += 11
    return samples, buffer[idx:]


def _parse_json(text: str, source_port: str) -> UsbImuSample | None:
    try:
        data = json.loads(text)
    except Exception:
        return None
    keys = {str(k).lower(): v for k, v in data.items()}
    if not any(k in keys for k in ("yaw", "yaw_deg", "pitch", "pitch_deg", "roll", "roll_deg")):
        return None
    return UsbImuSample(
        timestamp=time.time(),
        seq=_int(keys.get("seq")),
        yaw_deg=_float(keys.get("yaw_deg", keys.get("yaw"))),
        pitch_deg=_float(keys.get("pitch_deg", keys.get("pitch"))),
        roll_deg=_float(keys.get("roll_deg", keys.get("roll"))),
        gyro_x_dps=_float(keys.get("gyro_x_dps", keys.get("gx"))),
        gyro_y_dps=_float(keys.get("gyro_y_dps", keys.get("gy"))),
        gyro_z_dps=_float(keys.get("gyro_z_dps", keys.get("gz"))),
        accel_x_mps2=_float(keys.get("accel_x_mps2", keys.get("ax"))),
        accel_y_mps2=_float(keys.get("accel_y_mps2", keys.get("ay"))),
        accel_z_mps2=_float(keys.get("accel_z_mps2", keys.get("az"))),
        mag_x=_float(keys.get("mag_x", keys.get("mx"))),
        mag_y=_float(keys.get("mag_y", keys.get("my"))),
        mag_z=_float(keys.get("mag_z", keys.get("mz"))),
        temperature_c=_float(keys.get("temperature_c", keys.get("temp"))),
        status=str(keys.get("status", "OK")),
        protocol="json",
        source_port=source_port,
        raw=text,
    )


def _parse_key_value(text: str, protocol: str, source_port: str) -> UsbImuSample | None:
    pairs = {m.group(1).lower(): float(m.group(2)) for m in KEY_RE.finditer(text)}
    if not any(k in pairs for k in ("yaw", "pitch", "roll")):
        return None
    return UsbImuSample(
        timestamp=time.time(),
        yaw_deg=pairs.get("yaw"),
        pitch_deg=pairs.get("pitch"),
        roll_deg=pairs.get("roll"),
        accel_x_mps2=pairs.get("ax", pairs.get("accx")),
        accel_y_mps2=pairs.get("ay", pairs.get("accy")),
        accel_z_mps2=pairs.get("az", pairs.get("accz")),
        gyro_x_dps=pairs.get("gx", pairs.get("gyrox")),
        gyro_y_dps=pairs.get("gy", pairs.get("gyroy")),
        gyro_z_dps=pairs.get("gz", pairs.get("gyroz")),
        mag_x=pairs.get("mx", pairs.get("magx")),
        mag_y=pairs.get("my", pairs.get("magy")),
        mag_z=pairs.get("mz", pairs.get("magz")),
        temperature_c=pairs.get("temp", pairs.get("temperature")),
        status="OK",
        protocol="wheeltec_text" if protocol == "auto" else protocol,
        source_port=source_port,
        raw=text,
    )


def _parse_csv(text: str, source_port: str) -> UsbImuSample | None:
    if "," not in text:
        return None
    nums = [float(x) for x in NUM_RE.findall(text)]
    if len(nums) < 3:
        return None
    return UsbImuSample(
        timestamp=time.time(),
        yaw_deg=nums[0], pitch_deg=nums[1], roll_deg=nums[2],
        accel_x_mps2=nums[3] if len(nums) > 3 else None,
        accel_y_mps2=nums[4] if len(nums) > 4 else None,
        accel_z_mps2=nums[5] if len(nums) > 5 else None,
        gyro_x_dps=nums[6] if len(nums) > 6 else None,
        gyro_y_dps=nums[7] if len(nums) > 7 else None,
        gyro_z_dps=nums[8] if len(nums) > 8 else None,
        status="OK", protocol="csv", source_port=source_port, raw=text,
    )


def _float(value) -> float | None:
    try:
        return float(value)
    except Exception:
        return None


def _int(value) -> int | None:
    try:
        return int(value)
    except Exception:
        return None
