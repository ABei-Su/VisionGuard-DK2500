from __future__ import annotations

from typing import Any
import logging
import math
import time

from visionguard.lidar.mock_lidar import generate_mock_scan, smooth_summary, summarize_scan as summarize_mock_scan
from visionguard.lidar.types import LidarPoint, LidarScan, LidarSectorSummary

LOGGER = logging.getLogger(__name__)


class TMiniPlusLidar:
    """T-MINI PLUS 360 degree 2D LiDAR driver and mock source.

    Real mode implements the currently verified UART bring-up sequence:
    DTR=True, stop scan (A5 65), clear buffers, start scan (A5 60), then parse
    AA 55 point-cloud packets. The parser follows the common YDLIDAR-style
    packet layout and is deliberately tolerant so bring-up can proceed while the
    exact vendor document is being confirmed.
    """

    START_SCAN_CMD = bytes.fromhex("A5 60")
    STOP_SCAN_CMD = bytes.fromhex("A5 65")
    POINT_PACKET_SYNC = b"\xaa\x55"
    POINT_PACKET_HEADER_LEN = 10
    POINT_SAMPLE_SIZE = 3
    MAX_POINTS_PER_PACKET = 160

    def __init__(
        self,
        port: str = "/dev/ttyUSB0",
        baud: int = 230400,
        mode: str = "mock",
        timeout: float = 0.2,
        scenario: str = "clear_room",
        scan_hz: float = 10.0,
        angle_offset_deg: float = 0.0,
        points_per_scan: int = 360,
        max_distance_m: float = 12.0,
        min_quality: float | None = None,
        smoothing_alpha: float | None = None,
        history_size: int = 5,
        seed: int | None = None,
        **_: Any,
    ) -> None:
        self.port = str(port)
        self.baud = int(baud)
        self.mode = str(mode or "mock").lower()
        self.timeout = float(timeout)
        self.scenario = str(scenario or "clear_room")
        self.scan_hz = float(scan_hz)
        self.angle_offset_deg = float(angle_offset_deg)
        self.points_per_scan = int(points_per_scan)
        self.max_distance_m = float(max_distance_m)
        self.min_quality = min_quality
        self.smoothing_alpha = smoothing_alpha
        self.history_size = int(history_size)
        self.seed = seed
        self.serial: Any | None = None
        self._opened = False
        self._start_s = time.time()
        self._summary_history: dict[str, list[float]] = {}
        self._rx_buffer = bytearray()
        self.bytes_received = 0
        self.packets_received = 0
        self.points_received = 0
        self.last_raw_hex = ""

    def open(self) -> None:
        if self.mode == "mock":
            self._opened = True
            LOGGER.info("T-MINI PLUS LiDAR opened in mock mode, scenario=%s", self.scenario)
            return
        try:
            import serial
        except ImportError as exc:
            raise RuntimeError("pyserial is required for T-MINI PLUS real UART mode") from exc
        try:
            self.serial = serial.Serial(port=self.port, baudrate=self.baud, timeout=self.timeout)
            self._set_dtr(True)
            self.stop_scan()
            time.sleep(0.08)
            self.clear_buffers()
            self.start_scan()
            self._opened = True
            LOGGER.info("T-MINI PLUS serial opened on %s @ %s, DTR=True, scan started", self.port, self.baud)
        except Exception as exc:
            self.close()
            raise RuntimeError(f"Unable to open/start T-MINI PLUS serial port {self.port}: {exc}") from exc

    def is_open(self) -> bool:
        if self.mode == "mock":
            return self._opened
        return bool(self.serial is not None and getattr(self.serial, "is_open", False))

    def start_scan(self) -> None:
        self._write_command(self.START_SCAN_CMD)

    def stop_scan(self) -> None:
        self._write_command(self.STOP_SCAN_CMD)

    def clear_buffers(self) -> None:
        if self.serial is None:
            return
        for method in ("reset_input_buffer", "reset_output_buffer"):
            try:
                getattr(self.serial, method)()
            except Exception as exc:
                LOGGER.debug("T-MINI PLUS %s ignored: %s", method, exc)
        self._rx_buffer.clear()

    def read_scan(self) -> LidarScan:
        if self.mode == "mock":
            if not self._opened:
                self.open()
            elapsed = time.time() - self._start_s
            return generate_mock_scan(
                self.scenario,
                points_per_scan=self.points_per_scan,
                scan_hz=self.scan_hz,
                source="tmini_plus_mock",
                mode="mock",
                elapsed_s=elapsed,
                seed=self.seed,
                angle_offset_deg=self.angle_offset_deg,
            )
        if self.serial is None:
            self.open()
        assert self.serial is not None
        try:
            raw = self.serial.read(4096)
        except Exception as exc:
            raise RuntimeError(f"T-MINI PLUS serial read failed on {self.port}: {exc}") from exc
        self.bytes_received += len(raw)
        if raw:
            self.last_raw_hex = raw[:64].hex(" ")
        return self.parse_bytes(raw)

    def close(self) -> None:
        if self.serial is not None:
            try:
                self.stop_scan()
                time.sleep(0.03)
            except Exception as exc:
                LOGGER.debug("T-MINI PLUS stop ignored during close: %s", exc)
            try:
                self.serial.close()
            except Exception as exc:
                LOGGER.debug("T-MINI PLUS close ignored serial error: %s", exc)
            self.serial = None
        self._opened = False

    def release(self) -> None:
        self.close()

    def summarize_scan(self, scan: LidarScan) -> LidarSectorSummary:
        summary = summarize_mock_scan(scan, max_distance_m=self.max_distance_m, min_quality=self.min_quality)
        if self.history_size > 1 or self.smoothing_alpha is not None:
            summary = smooth_summary(summary, self._summary_history, history_size=self.history_size, smoothing_alpha=self.smoothing_alpha)
        return summary

    def parse_bytes(self, buffer: bytes | bytearray) -> LidarScan:
        """Parse AA 55 point-cloud packets from UART bytes.

        Packet layout handled here:
        AA 55 | CT | LSN | FSA lo hi | LSA lo hi | CS lo hi | LSN * (quality + uint16 distance)

        Distance is decoded as raw / 4.0 millimeters, and angles are linearly
        interpolated from FSA to LSA. Invalid/zero distances are kept as invalid
        points so diagnostics can still report packet and point counts.
        """
        if buffer:
            self._rx_buffer.extend(buffer)
        points: list[LidarPoint] = []
        packets = 0
        while True:
            sync_idx = self._rx_buffer.find(self.POINT_PACKET_SYNC)
            if sync_idx < 0:
                self._keep_possible_partial_sync()
                break
            if sync_idx > 0:
                del self._rx_buffer[:sync_idx]
            if len(self._rx_buffer) < self.POINT_PACKET_HEADER_LEN:
                break
            sample_count = int(self._rx_buffer[3])
            if sample_count <= 0 or sample_count > self.MAX_POINTS_PER_PACKET:
                del self._rx_buffer[0]
                continue
            packet_len = self.POINT_PACKET_HEADER_LEN + sample_count * self.POINT_SAMPLE_SIZE
            if len(self._rx_buffer) < packet_len:
                break
            packet = bytes(self._rx_buffer[:packet_len])
            del self._rx_buffer[:packet_len]
            decoded = self._decode_point_packet(packet)
            if decoded:
                packets += 1
                points.extend(decoded)
        self.packets_received += packets
        self.points_received += len(points)
        return LidarScan(
            timestamp=time.time(),
            points=points,
            scan_hz=None,
            source="tmini_plus_uart",
            mode="real",
            angle_offset_deg=self.angle_offset_deg,
            packet_count=packets,
            raw_bytes=len(buffer),
        )

    def _decode_point_packet(self, packet: bytes) -> list[LidarPoint]:
        if len(packet) < self.POINT_PACKET_HEADER_LEN or packet[:2] != self.POINT_PACKET_SYNC:
            return []
        ct = packet[2]
        sample_count = packet[3]
        fsa_raw = int.from_bytes(packet[4:6], "little", signed=False)
        lsa_raw = int.from_bytes(packet[6:8], "little", signed=False)
        start_angle = self._decode_angle_deg(fsa_raw)
        end_angle = self._decode_angle_deg(lsa_raw)
        span = (end_angle - start_angle) % 360.0
        points: list[LidarPoint] = []
        for idx in range(sample_count):
            offset = self.POINT_PACKET_HEADER_LEN + idx * self.POINT_SAMPLE_SIZE
            quality = packet[offset]
            raw_distance = int.from_bytes(packet[offset + 1:offset + 3], "little", signed=False)
            distance_mm = raw_distance / 4.0
            valid = math.isfinite(distance_mm) and distance_mm > 0.0
            if sample_count <= 1:
                angle = start_angle
            else:
                angle = (start_angle + span * idx / (sample_count - 1)) % 360.0
            angle = (angle + self.angle_offset_deg) % 360.0
            points.append(LidarPoint(angle_deg=angle, distance_m=distance_mm / 1000.0, quality=quality, valid=valid))
        return points

    @staticmethod
    def _decode_angle_deg(raw: int) -> float:
        return ((raw >> 1) / 64.0) % 360.0

    def _write_command(self, command: bytes) -> None:
        if self.serial is None:
            return
        try:
            self.serial.write(command)
            self.serial.flush()
        except Exception as exc:
            raise RuntimeError(f"Failed to write T-MINI PLUS command {command.hex(' ')}: {exc}") from exc

    def _set_dtr(self, enabled: bool) -> None:
        if self.serial is None:
            return
        try:
            self.serial.dtr = bool(enabled)
        except Exception:
            try:
                self.serial.setDTR(bool(enabled))
            except Exception as exc:
                LOGGER.warning("Unable to set T-MINI PLUS DTR=%s: %s", enabled, exc)

    def _keep_possible_partial_sync(self) -> None:
        if not self._rx_buffer:
            return
        if self._rx_buffer[-1:] == self.POINT_PACKET_SYNC[:1]:
            del self._rx_buffer[:-1]
        else:
            self._rx_buffer.clear()
