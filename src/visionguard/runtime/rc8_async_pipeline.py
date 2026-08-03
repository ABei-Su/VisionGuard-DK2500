"""Lightweight asynchronous runtime pipeline for RC8 live console.

This module only reads devices and caches latest state. It does not change
LiDAR, H30, G60, YOLO, TTC, or fusion rules.
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

try:
    import cv2  # type: ignore
except Exception:  # pragma: no cover - optional in headless/unit contexts
    cv2 = None  # type: ignore

try:
    from openvino import Core  # type: ignore
except Exception:  # pragma: no cover
    Core = None  # type: ignore

from visionguard.fusion.g60_context import evaluate_g60_context
from visionguard.fusion.h30_pose_risk import H30PoseRiskEvaluator
from visionguard.gnss.g60_adapter import G60Adapter
from visionguard.imu.h30_adapter import DEFAULT_H30_YIS_BAUD, DEFAULT_H30_YIS_PORT, H30PoseAdapter, pose_from_frame
from visionguard.lidar.tmini_plus import LidarPoint, TMiniPlusLidar
from visionguard.sensors.g60_nmea import resolve_g60_port

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
DEFAULT_LIDAR_BAUD = 230400
from visionguard.yolo.openvino_yolo import OpenVINOYOLO

SAFETY_CLASSES = [
    "person",
    "bicycle",
    "motorcycle",
    "car",
    "bus",
    "truck",
    "traffic light",
    "stop sign",
]
RIDING_CLASSES = SAFETY_CLASSES + ["dog", "cat"]

FP_MODEL = Path("models/yolov8n_openvino_model/yolov8n.xml")
INT8_MODEL = Path("models/yolov8n_openvino_int8_rc2/yolov8n_int8.xml")

# Low-latency camera profiles favor MJPG and modest resolution. They do not
# change physical device mapping or the display orientation rules.
LOW_LATENCY_CAMERA_PROFILES: Dict[str, List[tuple[str, int, int, int]]] = {
    "front_main": [
        ("MJPG", 1280, 720, 30),
        ("MJPG", 640, 480, 60),
        ("MJPG", 640, 480, 30),
    ],
    "rear_left": [
        ("MJPG", 1280, 720, 60),
        ("MJPG", 640, 480, 120),
        ("MJPG", 640, 480, 60),
        ("MJPG", 640, 480, 30),
        ("MJPG", 1280, 720, 30),
    ],
    "rear_right": [
        ("MJPG", 1280, 720, 60),
        ("MJPG", 640, 480, 120),
        ("MJPG", 640, 480, 60),
        ("MJPG", 640, 480, 30),
        ("MJPG", 1280, 720, 30),
    ],
}


def _now() -> float:
    return time.time()


def _age_ms(ts: Optional[float]) -> Optional[float]:
    if not ts:
        return None
    return max(0.0, (_now() - ts) * 1000.0)


def _distance_mm(value_m: Optional[float]) -> Optional[int]:
    if value_m is None or not math.isfinite(value_m):
        return None
    return int(round(value_m * 1000.0))


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        out = float(value)
        if math.isfinite(out):
            return out
    except Exception:
        pass
    return default


def _path_exists(path: str) -> bool:
    try:
        return Path(str(path)).exists()
    except Exception:
        return False


def _decode_fourcc(value: Any) -> str:
    try:
        code = int(value or 0)
        if code <= 0:
            return ""
        chars = [chr((code >> (8 * i)) & 0xFF) for i in range(4)]
        text = "".join(ch for ch in chars if ch.isprintable()).strip()
        return text or str(code)
    except Exception:
        return ""


def _camera_profile_candidates(name: str, width: int, height: int, fps: int) -> List[tuple[str, int, int, int]]:
    profiles = list(LOW_LATENCY_CAMERA_PROFILES.get(name, []))
    requested = ("MJPG", int(width), int(height), int(fps))
    if requested not in profiles:
        profiles.append(requested)
    return profiles


def _open_video_capture(device: str) -> Any:
    cap = None
    if cv2 is not None and hasattr(cv2, "CAP_V4L2"):
        try:
            cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
        except Exception:
            cap = None
    if cap is None or not cap.isOpened():
        try:
            if cap is not None:
                cap.release()
        except Exception:
            pass
        cap = cv2.VideoCapture(device)
    return cap


def _set_capture_property(cap: Any, prop: int, value: Any) -> None:
    try:
        cap.set(prop, value)
    except Exception:
        pass


def _configure_capture(cap: Any, fourcc_name: str, width: int, height: int, fps: int) -> None:
    if cv2 is None:
        return
    if hasattr(cv2, "CAP_PROP_BUFFERSIZE"):
        _set_capture_property(cap, cv2.CAP_PROP_BUFFERSIZE, 1)
    if fourcc_name:
        _set_capture_property(cap, cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*fourcc_name[:4]))
    _set_capture_property(cap, cv2.CAP_PROP_FRAME_WIDTH, int(width))
    _set_capture_property(cap, cv2.CAP_PROP_FRAME_HEIGHT, int(height))
    _set_capture_property(cap, cv2.CAP_PROP_FPS, int(fps))
    if hasattr(cv2, "CAP_PROP_READ_TIMEOUT_MSEC"):
        _set_capture_property(cap, cv2.CAP_PROP_READ_TIMEOUT_MSEC, 800)
    if hasattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC"):
        _set_capture_property(cap, cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 1200)


def _capture_profile(cap: Any) -> Dict[str, Any]:
    if cv2 is None:
        return {}
    return {
        "actual_width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0),
        "actual_height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0),
        "actual_fps": float(cap.get(cv2.CAP_PROP_FPS) or 0.0),
        "actual_fourcc": _decode_fourcc(cap.get(cv2.CAP_PROP_FOURCC) if hasattr(cv2, "CAP_PROP_FOURCC") else 0),
    }


def _select_openvino_device(requested: str) -> tuple[str, List[str], str]:
    requested_u = (requested or "AUTO").upper()
    devices: List[str] = []
    note = ""
    if Core is not None:
        try:
            devices = list(Core().available_devices)
        except Exception as exc:
            note = f"openvino_device_probe_failed:{exc}"
    if requested_u == "AUTO":
        if "NPU" in devices:
            return "NPU", devices, note
        if "CPU" in devices:
            return "CPU", devices, note
        return "CPU", devices, note or "openvino_devices_unknown"
    if requested_u == "NPU" and devices and "NPU" not in devices and "CPU" in devices:
        return "CPU", devices, "requested_npu_not_available_fallback_cpu"
    return requested_u, devices, note


def class_profile_to_allowed(profile: str) -> List[str]:
    p = (profile or "safety").lower()
    if p in {"riding", "demo"}:
        return list(RIDING_CLASSES)
    return list(SAFETY_CLASSES)


class StoppableWorker:
    """Small worker base with safe start/stop/join semantics."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.thread: Optional[threading.Thread] = None
        self.error: str = ""
        self.started = False
        self.opened = False

    def start(self) -> None:
        if self.thread and self.thread.is_alive():
            return
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._run_guarded, name=self.name, daemon=True)
        self.thread.start()
        self.started = True

    def _run_guarded(self) -> None:
        try:
            self.run()
        except Exception as exc:  # noqa: BLE001 - worker must not crash process
            with self.lock:
                self.error = f"{type(exc).__name__}: {exc}"
        finally:
            try:
                self.close()
            except Exception:
                pass

    def run(self) -> None:  # pragma: no cover - abstract
        raise NotImplementedError

    def stop(self) -> None:
        self.stop_event.set()

    def join(self, timeout: float = 2.0) -> None:
        if self.thread:
            self.thread.join(timeout=timeout)

    def close(self) -> None:
        pass

    def snapshot(self) -> Dict[str, Any]:
        with self.lock:
            return {"started": self.started, "opened": self.opened, "error": self.error}


class CameraCaptureWorker(StoppableWorker):
    """Read a camera in its own thread and keep only the latest frame."""

    def __init__(self, name: str, device: str, width: int = 1280, height: int = 720, fps: int = 30) -> None:
        super().__init__(f"rc8-camera-{name}")
        self.camera_name = name
        self.device = device
        self.request_width = width
        self.request_height = height
        self.request_fps = fps
        self.cap: Any = None
        self.latest_frame: Any = None
        self.latest_ts: Optional[float] = None
        self.frames_seen = 0
        self.failed_reads = 0
        self.dropped_count = 0
        self.fps = 0.0
        self.actual_width = 0
        self.actual_height = 0
        self.actual_fps = 0.0
        self.actual_fourcc = ""
        self.requested_fourcc = "MJPG"
        self.active_profile: Dict[str, Any] = {}
        self.low_latency_profile = True
        self.grab_retrieve_enabled = True
        self.profile_logged = False
        self.open_attempts = 0
        self.reconnect_count = 0
        self.last_open_attempt_s: Optional[float] = None
        self.last_success_ts: Optional[float] = None
        self.stale_threshold_ms = 1500.0 if name == "front_main" else 2200.0
        self.is_stale = False
        self.reconnecting = False
        self.last_error = ""
        self.watchdog_thread: Optional[threading.Thread] = None
        self.watchdog_last_reopen_s = 0.0
        self.reopen_requested = False

    def start(self) -> None:
        super().start()
        if self.watchdog_thread is None or not self.watchdog_thread.is_alive():
            self.watchdog_thread = threading.Thread(target=self._watchdog_loop, name=f"rc8-camera-watchdog-{self.camera_name}", daemon=True)
            self.watchdog_thread.start()

    def _watchdog_loop(self) -> None:
        while not self.stop_event.is_set():
            time.sleep(0.25)
            age = _age_ms(self.latest_ts)
            opened = bool(self.opened)
            if opened and age is not None and age > self.stale_threshold_ms and _now() - self.watchdog_last_reopen_s > 1.0:
                self.watchdog_last_reopen_s = _now()
                with self.lock:
                    self.is_stale = True
                    self.reconnecting = True
                    self.last_error = f"camera_stale_watchdog_reopen age_ms={age:.0f}"
                    self.error = self.last_error
                self.reconnect_count += 1
                self.reopen_requested = True
            elif opened and self.latest_ts is None and self.last_open_attempt_s and (_now() - self.last_open_attempt_s) * 1000.0 > self.stale_threshold_ms * 2 and _now() - self.watchdog_last_reopen_s > 1.0:
                self.watchdog_last_reopen_s = _now()
                with self.lock:
                    self.reconnecting = True
                    self.last_error = "camera_no_first_frame_watchdog_reopen"
                    self.error = self.last_error
                self.reconnect_count += 1
                self.reopen_requested = True

    def _release_capture(self) -> None:
        cap = self.cap
        self.cap = None
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass
        with self.lock:
            self.opened = False

    def _open_capture(self) -> bool:
        self._release_capture()
        self.open_attempts += 1
        self.last_open_attempt_s = _now()
        attempts = _camera_profile_candidates(self.camera_name, self.request_width, self.request_height, self.request_fps)
        attempts.append(("", self.request_width, self.request_height, self.request_fps))
        seen: set[tuple[str, int, int, int]] = set()
        for fourcc_name, width, height, fps in attempts:
            profile_key = (fourcc_name, int(width), int(height), int(fps))
            if profile_key in seen:
                continue
            seen.add(profile_key)
            cap = _open_video_capture(self.device)
            if cap is None or not cap.isOpened():
                try:
                    if cap is not None:
                        cap.release()
                except Exception:
                    pass
                continue
            _configure_capture(cap, fourcc_name, width, height, fps)
            ok, test_frame = False, None
            try:
                ok, test_frame = cap.read()
            except Exception:
                ok, test_frame = False, None
            if not ok or test_frame is None:
                try:
                    cap.release()
                except Exception:
                    pass
                continue
            actual = _capture_profile(cap)
            actual_fps = float(actual.get("actual_fps") or 0.0)
            # If a high-FPS request is silently downgraded to 30 FPS, prefer the
            # next lower-resolution profile to reduce USB/decode/UI latency.
            if int(fps) > 45 and actual_fps > 0 and actual_fps < float(fps) * 0.75:
                try:
                    cap.release()
                except Exception:
                    pass
                continue
            self.cap = cap
            with self.lock:
                self.opened = True
                self.reconnecting = False
                self.error = ""
                self.last_error = ""
                self.request_width = int(width)
                self.request_height = int(height)
                self.request_fps = int(fps)
                self.requested_fourcc = fourcc_name or "DEFAULT"
                self.actual_width = int(actual.get("actual_width") or 0)
                self.actual_height = int(actual.get("actual_height") or 0)
                self.actual_fps = float(actual.get("actual_fps") or 0.0)
                self.actual_fourcc = str(actual.get("actual_fourcc") or "")
                self.active_profile = {
                    "requested_fourcc": self.requested_fourcc,
                    "requested_width": self.request_width,
                    "requested_height": self.request_height,
                    "requested_fps": self.request_fps,
                    "actual_width": self.actual_width,
                    "actual_height": self.actual_height,
                    "actual_fps": self.actual_fps,
                    "actual_fourcc": self.actual_fourcc,
                }
            if not self.profile_logged:
                print(
                    "RC12_CAMERA_LOW_LATENCY_PROFILE "
                    f"name={self.camera_name} device={self.device} "
                    f"requested={self.requested_fourcc}:{self.request_width}x{self.request_height}@{self.request_fps} "
                    f"actual={self.actual_fourcc or 'unknown'}:{self.actual_width}x{self.actual_height}@{self.actual_fps:.1f}"
                )
                self.profile_logged = True
            return True
        exists = _path_exists(self.device)
        with self.lock:
            self.opened = False
            self.reconnecting = True
            self.last_error = f"camera_open_failed:{self.device}" if exists else f"camera_device_missing:{self.device}"
            self.error = self.last_error
        return False

    def _read_frame_low_latency(self) -> tuple[bool, Any]:
        if self.cap is None:
            return False, None
        if self.grab_retrieve_enabled and self.frames_seen > 0:
            try:
                if self.cap.grab():
                    return self.cap.retrieve()
            except Exception:
                pass
        return self.cap.read()

    def run(self) -> None:
        if cv2 is None:
            with self.lock:
                self.error = "cv2_not_available"
            return
        tick_t = _now()
        tick_frames = 0
        consecutive_failures = 0
        while not self.stop_event.is_set():
            if self.latest_ts and _age_ms(self.latest_ts) is not None and _age_ms(self.latest_ts) > self.stale_threshold_ms:
                with self.lock:
                    self.is_stale = True
                    self.reconnecting = True
                    self.last_error = "camera_stale_reopening"
                    self.error = "camera_stale_reopening"
                self.reconnect_count += 1
                self._release_capture()
                time.sleep(0.2)
                continue
            if self.reopen_requested:
                self.reopen_requested = False
                self._release_capture()
                time.sleep(0.2)
            if self.cap is None or not self.opened:
                if not self._open_capture():
                    time.sleep(1.0)
                    continue
                consecutive_failures = 0
            ok, frame = self._read_frame_low_latency()
            if self.stop_event.is_set():
                break
            now = _now()
            if not ok or frame is None:
                consecutive_failures += 1
                with self.lock:
                    self.failed_reads += 1
                    self.dropped_count += 1
                    self.last_error = "camera_read_failed"
                    self.error = "camera_read_failed"
                if consecutive_failures >= max(30, self.request_fps * 2):
                    with self.lock:
                        self.reconnecting = True
                        self.is_stale = True
                        self.last_error = "camera_read_failed_reopening"
                        self.error = "camera_read_failed_reopening"
                    self.reconnect_count += 1
                    self._release_capture()
                    time.sleep(0.3)
                    continue
                time.sleep(0.02)
                continue
            consecutive_failures = 0
            tick_frames += 1
            with self.lock:
                self.latest_frame = frame
                self.latest_ts = now
                self.last_success_ts = now
                self.frames_seen += 1
                self.is_stale = False
                self.reconnecting = False
                self.error = ""
            if now - tick_t >= 1.0:
                with self.lock:
                    self.fps = tick_frames / max(now - tick_t, 1e-6)
                tick_t = now
                tick_frames = 0

    def close(self) -> None:
        self._release_capture()

    def snapshot(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "name": self.camera_name,
                "device": self.device,
                "opened": self.opened,
                "error": self.error,
                "last_error": self.last_error or self.error,
                "frame": self.latest_frame,
                "timestamp_s": self.latest_ts,
                "age_ms": _age_ms(self.latest_ts),
                "fps": self.fps,
                "frames_seen": self.frames_seen,
                "failed_reads": self.failed_reads,
                "dropped_count": self.dropped_count,
                "actual_width": self.actual_width,
                "actual_height": self.actual_height,
                "actual_fps": self.actual_fps,
                "actual_fourcc": self.actual_fourcc,
                "requested_width": self.request_width,
                "requested_height": self.request_height,
                "requested_fps": self.request_fps,
                "requested_fourcc": self.requested_fourcc,
                "low_latency_profile": self.low_latency_profile,
                "grab_retrieve_enabled": self.grab_retrieve_enabled,
                "active_profile": dict(self.active_profile),
                "is_stale": bool(self.is_stale or (_age_ms(self.latest_ts) is not None and _age_ms(self.latest_ts) > self.stale_threshold_ms)),
                "reconnecting": bool(self.reconnecting or self.reopen_requested),
                "stale_threshold_ms": self.stale_threshold_ms,
                "status": "RECONNECTING" if bool(self.reconnecting or self.reopen_requested) else "STALE" if bool(self.is_stale or (_age_ms(self.latest_ts) is not None and _age_ms(self.latest_ts) > self.stale_threshold_ms)) else "LIVE" if self.opened and self.latest_ts else "NO_FRAME",
                "open_attempts": self.open_attempts,
                "reconnect_count": self.reconnect_count,
                "last_open_attempt_s": self.last_open_attempt_s,
                "last_success_ts": self.last_success_ts,
            }


class LidarWorker(StoppableWorker):
    """Read T-mini Plus LiDAR in a background thread."""

    def __init__(self, port: str = DEFAULT_LIDAR_PORT, baud: int = DEFAULT_LIDAR_BAUD) -> None:
        super().__init__("rc8-lidar")
        self.port = port
        self.baud = baud
        self.lidar: Optional[TMiniPlusLidar] = None
        self.points: deque[LidarPoint] = deque(maxlen=6000)
        self.latest_ts: Optional[float] = None
        self.packets = 0
        self.point_count = 0
        self.byte_count = 0
        self.summary: Dict[str, Any] = {}
        self.status = "UNKNOWN"
        self.open_attempts = 0
        self.reconnect_count = 0
        self.last_packet_ts: Optional[float] = None

    def _close_lidar(self) -> None:
        if self.lidar is not None:
            try:
                self.lidar.close()
            except Exception:
                pass
        self.lidar = None
        with self.lock:
            self.opened = False

    def _open_lidar(self) -> bool:
        self._close_lidar()
        self.open_attempts += 1
        try:
            self.lidar = TMiniPlusLidar(port=self.port, baud=self.baud, mode="real", timeout=0.02, history_size=1)
            self.lidar.open()
        except Exception as exc:
            self._close_lidar()
            exists = _path_exists(self.port)
            with self.lock:
                self.status = "DISCONNECTED" if not exists else "RECONNECTING"
                self.error = f"lidar_open_failed:{exc}"
            return False
        with self.lock:
            self.opened = True
            self.status = "WAITING_RETURNS"
            self.error = ""
        return True

    def run(self) -> None:
        while not self.stop_event.is_set():
            if self.lidar is None or not self.opened:
                if not self._open_lidar():
                    time.sleep(1.0)
                    continue
            try:
                scan = self.lidar.read_scan()
            except Exception as exc:
                self.reconnect_count += 1
                with self.lock:
                    self.status = "RECONNECTING"
                    self.error = f"lidar_read_failed:{exc}"
                self._close_lidar()
                time.sleep(0.5)
                continue
            now = _now()
            if not getattr(scan, "packet_count", 0) and not scan.points:
                with self.lock:
                    self.status = "WAITING_RETURNS"
                    self.error = ""
                time.sleep(0.005)
                continue
            for point in scan.points:
                self.points.append(point)
            summary_obj = self.lidar.summarize_scan(scan)
            nearest_mm = _distance_mm(summary_obj.nearest_distance_m)
            status = "OK"
            if nearest_mm is None:
                status = "UNKNOWN"
            elif nearest_mm <= 500:
                status = "DANGER"
            elif nearest_mm <= 1000:
                status = "WARNING"
            summary = {
                "nearest_mm": nearest_mm,
                "front_mm": _distance_mm(summary_obj.front_min_m),
                "left_mm": _distance_mm(summary_obj.left_min_m),
                "right_mm": _distance_mm(summary_obj.right_min_m),
                "back_mm": _distance_mm(summary_obj.rear_min_m),
                "coverage_ratio": getattr(summary_obj, "coverage_ratio", None),
                "nearest_zone": getattr(summary_obj, "nearest_zone", None),
                "points": len(scan.points),
                "packets": int(getattr(scan, "packet_count", 0) or 0),
            }
            with self.lock:
                self.latest_ts = now
                self.packets += int(getattr(scan, "packet_count", 0) or 0)
                self.point_count += len(scan.points)
                self.byte_count += int(getattr(scan, "raw_bytes", 0) or 0)
                self.summary = summary
                self.status = status
                self.last_packet_ts = now
                self.error = ""

    def close(self) -> None:
        self._close_lidar()

    def snapshot(self) -> Dict[str, Any]:
        with self.lock:
            points = list(self.points)[-2000:]
            summary = dict(self.summary)
            summary.update(
                {
                    "status": self.status,
                    "port": self.port,
                    "baud": self.baud,
                    "opened": self.opened,
                    "error": self.error,
                    "timestamp_s": self.latest_ts,
                    "age_ms": _age_ms(self.latest_ts),
                    "lidar_packets": self.packets,
                    "lidar_points": self.point_count,
                    "lidar_bytes": self.byte_count,
                    "points_xyz": points,
                    "returns_live": bool(self.point_count > 0),
                    "open_attempts": self.open_attempts,
                    "reconnect_count": self.reconnect_count,
                    "last_packet_ts": self.last_packet_ts,
                }
            )
            return summary


class H30Worker(StoppableWorker):
    """Read H30 pose through the existing read-only adapter."""

    def __init__(
        self,
        port: str = DEFAULT_H30_YIS_PORT,
        baud: int = DEFAULT_H30_YIS_BAUD,
        warn_deg: float = 25.0,
        danger_deg: float = 45.0,
        debounce_seconds: float = 0.5,
        fusion_allowed: bool = False,
        alert_allowed: bool = False,
    ) -> None:
        super().__init__("rc8-h30")
        self.port = port
        self.baud = baud
        self.adapter = H30PoseAdapter(port=port, baud=baud)
        self.evaluator = H30PoseRiskEvaluator(warn_deg=warn_deg, danger_deg=danger_deg, debounce_seconds=debounce_seconds)
        self.fusion_allowed = fusion_allowed
        self.alert_allowed = alert_allowed
        self.latest_pose: Dict[str, Any] = {}
        self.latest_risk: Any = None
        self.latest_ts: Optional[float] = None
        self.frames_seen = 0
        self.valid_frames = 0
        self.invalid_frames = 0
        self.valid_rate = 0.0

    def run(self) -> None:
        self.adapter.open()
        self.opened = True
        try:
            time.sleep(0.2)
            self.adapter.reset_input_buffer()
        except Exception:
            pass
        while not self.stop_event.is_set():
            frames = self.adapter.reader.read_frames(1, timeout_s=0.05, chunk_size=67) if self.adapter.reader else []
            if not frames:
                time.sleep(0.005)
                continue
            frame = frames[-1]
            pose = pose_from_frame(frame)
            now = _now()
            self.frames_seen += 1
            valid = bool(pose.valid and pose.checksum_ok)
            if valid:
                self.valid_frames += 1
            else:
                self.invalid_frames += 1
            self.valid_rate = self.valid_frames / max(self.frames_seen, 1)
            accel = pose.accel_xyz or (None, None, None)
            gyro = pose.gyro_xyz or (None, None, None)
            quat = pose.quaternion or (None, None, None, None)
            accel_norm = math.sqrt(sum(_safe_float(v) ** 2 for v in accel if v is not None)) if all(v is not None for v in accel) else None
            quat_norm = math.sqrt(sum(_safe_float(v) ** 2 for v in quat if v is not None)) if all(v is not None for v in quat) else None
            risk = self.evaluator.evaluate(
                pitch_deg=pose.pitch_deg,
                roll_deg=pose.roll_deg,
                yaw_deg=pose.yaw_deg,
                valid=valid,
                accel_norm=accel_norm,
                quat_norm=quat_norm,
                timestamp_s=now,
                fusion_allowed=self.fusion_allowed,
                alert_allowed=self.alert_allowed,
            )
            pose_dict = {
                "timestamp_s": now,
                "valid": valid,
                "checksum_ok": pose.checksum_ok,
                "pitch_deg": pose.pitch_deg,
                "roll_deg": pose.roll_deg,
                "yaw_deg": pose.yaw_deg,
                "accel_xyz": accel,
                "gyro_xyz": gyro,
                "quaternion": quat,
                "accel_norm": accel_norm,
                "quat_norm": quat_norm,
            }
            with self.lock:
                self.latest_pose = pose_dict
                self.latest_risk = risk
                self.latest_ts = now
                self.error = ""

    def close(self) -> None:
        try:
            self.adapter.close()
        except Exception:
            pass
        with self.lock:
            self.opened = False

    def snapshot(self) -> Dict[str, Any]:
        with self.lock:
            risk = self.latest_risk
            return {
                "opened": self.opened,
                "port": self.port,
                "baud": self.baud,
                "error": self.error,
                "timestamp_s": self.latest_ts,
                "age_ms": _age_ms(self.latest_ts),
                "frames_seen": self.frames_seen,
                "valid_frames": self.valid_frames,
                "invalid_frames": self.invalid_frames,
                "valid_rate": self.valid_rate,
                "pose": dict(self.latest_pose),
                "pose_risk": risk,
                "pose_status": getattr(risk, "h30_pose_status", "INVALID") if risk else "INVALID",
                "pose_score": getattr(risk, "h30_pose_score", 0.0) if risk else 0.0,
                "pose_reason": getattr(risk, "h30_pose_reason", "H30_NO_DATA") if risk else "H30_NO_DATA",
                "yaw_display_only": True,
                "fusion_enabled": self.fusion_allowed,
                "alert_enabled": self.alert_allowed,
            }


class G60Worker(StoppableWorker):
    """Read G60 GNSS state through the existing read-only adapter."""

    def __init__(
        self,
        port: str,
        baud: int,
        stale_seconds: float = 3.0,
        min_satellites: int = 4,
        max_hdop: float = 4.0,
        context_enabled: bool = False,
        fusion_allowed: bool = False,
        alert_allowed: bool = False,
    ) -> None:
        super().__init__("rc8-g60")
        self.port = resolve_g60_port(port, include_tty_probe=True)
        self.baud = baud
        self.adapter = G60Adapter(port=self.port, baud=baud, stale_seconds=stale_seconds)
        self.min_satellites = min_satellites
        self.max_hdop = max_hdop
        self.context_enabled = context_enabled
        self.fusion_allowed = fusion_allowed
        self.alert_allowed = alert_allowed
        self.latest_state: Any = None
        self.latest_context: Any = None
        self.latest_ts: Optional[float] = None
        self.reads = 0
        self.open_attempts = 0
        self.reconnect_count = 0

    def _close_adapter(self) -> None:
        try:
            self.adapter.close()
        except Exception:
            pass
        with self.lock:
            self.opened = False

    def _open_adapter(self) -> bool:
        self._close_adapter()
        self.open_attempts += 1
        try:
            self.adapter.open()
        except Exception as exc:
            exists = _path_exists(self.port)
            with self.lock:
                self.opened = False
                self.error = f"g60_open_failed:{exc}" if exists else f"g60_port_missing:{self.port}"
            return False
        with self.lock:
            self.opened = True
            self.reconnecting = False
            self.error = ""
        return True

    def run(self) -> None:
        while not self.stop_event.is_set():
            if not self.opened:
                if not self._open_adapter():
                    time.sleep(1.0)
                    continue
            try:
                state = self.adapter.read_state(max_lines=16)
            except Exception as exc:
                self.reconnect_count += 1
                with self.lock:
                    self.error = f"g60_read_failed:{exc}"
                self._close_adapter()
                time.sleep(0.5)
                continue
            now = _now()
            context = evaluate_g60_context(
                state,
                enable_g60_context=self.context_enabled,
                enable_g60_fusion=self.fusion_allowed,
                enable_g60_alerts=self.alert_allowed,
                min_satellites=self.min_satellites,
                max_hdop=self.max_hdop,
            )
            with self.lock:
                self.latest_state = state
                self.latest_context = context
                self.latest_ts = now
                self.reads += 1
                self.error = ""
            time.sleep(0.02)

    def close(self) -> None:
        self._close_adapter()

    def snapshot(self) -> Dict[str, Any]:
        with self.lock:
            state = self.latest_state
            context = self.latest_context
            sentence_counts = getattr(state, "sentence_counts", {}) if state else {}
            return {
                "opened": self.opened,
                "port": self.port,
                "baud": self.baud,
                "error": self.error,
                "timestamp_s": self.latest_ts,
                "age_ms": _age_ms(self.latest_ts),
                "reads": self.reads,
                "open_attempts": self.open_attempts,
                "reconnect_count": self.reconnect_count,
                "state": state,
                "context": context,
                "status_text": getattr(state, "status_text", "G60_UNAVAILABLE") if state else "G60_UNAVAILABLE",
                "fix_valid": bool(getattr(state, "fix_valid", False)) if state else False,
                "fix_quality": getattr(state, "fix_quality", None) if state else None,
                "rmc_status": getattr(state, "rmc_status", None) if state else None,
                "latitude_deg": getattr(state, "latitude_deg", None) if state else None,
                "longitude_deg": getattr(state, "longitude_deg", None) if state else None,
                "altitude_m": getattr(state, "altitude_m", None) if state else None,
                "speed_mps": getattr(state, "speed_mps", None) if state else None,
                "speed_kmh": getattr(state, "speed_kmh", None) if state else None,
                "course_deg": getattr(state, "course_deg", None) if state else None,
                "num_satellites": getattr(state, "num_satellites", None) if state else None,
                "satellites_in_view": getattr(state, "satellites_in_view", None) if state else None,
                "hdop": getattr(state, "hdop", None) if state else None,
                "pdop": getattr(state, "pdop", None) if state else None,
                "vdop": getattr(state, "vdop", None) if state else None,
                "antenna_status": getattr(state, "antenna_status", None) if state else None,
                "checksum_ok_count": getattr(state, "checksum_ok_count", 0) if state else 0,
                "checksum_fail_count": getattr(state, "checksum_fail_count", 0) if state else 0,
                "sentence_counts": dict(sentence_counts) if sentence_counts else {},
                "context_status": getattr(context, "g60_context_status", "UNAVAILABLE") if context else "UNAVAILABLE",
                "context_score": getattr(context, "g60_context_score", 0.0) if context else 0.0,
                "context_reason": getattr(context, "g60_context_reason", "G60_NO_DATA") if context else "G60_NO_DATA",
                "course_display_only": True,
                "no_fix_no_risk": True,
                "fusion_enabled": self.fusion_allowed,
                "alert_enabled": self.alert_allowed,
            }


class YoloWorker(StoppableWorker):
    """Run YOLO on latest camera frames at a bounded target FPS."""

    def __init__(
        self,
        mode: str,
        camera_workers: Dict[str, CameraCaptureWorker],
        camera_selector: str = "front",
        device: str = "AUTO",
        model_path: Optional[str] = None,
        prefer_int8: bool = False,
        class_profile: str = "safety",
        conf: float = 0.35,
        every_n: int = 3,
        target_fps: float = 5.0,
    ) -> None:
        super().__init__("rc8-yolo")
        self.mode = (mode or "off").lower()
        self.camera_workers = camera_workers
        self.camera_selector = camera_selector or "front"
        self.requested_device = device or "AUTO"
        self.model_path = model_path
        self.prefer_int8 = prefer_int8
        self.class_profile = class_profile
        self.conf = conf
        self.every_n = max(1, int(every_n or 1))
        self.target_fps = max(0.1, float(target_fps or 5.0))
        self.yolo: Optional[OpenVINOYOLO] = None
        self.available = False
        self.real_available = False
        self.selected_device = "OFF"
        self.available_devices: List[str] = []
        self.selected_model = ""
        self.detections_by_camera: Dict[str, List[Any]] = {}
        self.last_latency_ms: Optional[float] = None
        self.fps = 0.0
        self.infer_count = 0
        self.total_detections = 0
        self.last_infer_ts: Optional[float] = None
        self.last_infer_start_ts: Optional[float] = None
        self.last_frame_counts: Dict[str, int] = {}
        self.max_detection_age_ms = 1000.0
        self.skip_if_busy = True

    def _target_camera_names(self) -> List[str]:
        selector = (self.camera_selector or "front").lower().replace(" ", "")
        alias = {"front": "front_main", "left": "rear_left", "right": "rear_right"}
        if selector == "all":
            return [n for n in ("front_main", "rear_left", "rear_right") if n in self.camera_workers]
        names = []
        for part in selector.split(","):
            if not part:
                continue
            names.append(alias.get(part, part))
        return [n for n in names if n in self.camera_workers] or ["front_main"]

    def _candidate_models(self) -> List[str]:
        if self.model_path:
            return [self.model_path]
        candidates: List[str] = []
        if self.prefer_int8 and INT8_MODEL.exists():
            candidates.append(str(INT8_MODEL))
        if FP_MODEL.exists():
            candidates.append(str(FP_MODEL))
        return candidates

    def _load(self) -> None:
        if self.mode == "off":
            self.selected_device = "OFF"
            self.available = False
            self.real_available = False
            self.error = "YOLO_OFF_INTENTIONAL"
            return
        selected_device, devices, note = _select_openvino_device(self.requested_device)
        self.selected_device = selected_device
        self.available_devices = devices
        candidates = self._candidate_models()
        if not candidates and self.mode != "mock":
            self.error = "yolo_model_not_found"
            return
        last_error = ""
        if self.mode == "mock":
            config = {
                "mode": "mock",
                "model": candidates[0] if candidates else str(FP_MODEL),
                "device": selected_device,
                "allowed_classes": class_profile_to_allowed(self.class_profile),
                "conf": self.conf,
            }
            self.yolo = OpenVINOYOLO(config, mock=True)
            self.yolo.load()
            self.selected_model = str(config["model"])
            self.available = True
            self.real_available = False
            self.opened = True
            self.error = note
            return
        for candidate in candidates:
            config = {
                "mode": "real",
                "model": candidate,
                "device": selected_device,
                "input_size": 640,
                "conf": self.conf,
                "iou": 0.45,
                "allowed_classes": class_profile_to_allowed(self.class_profile),
            }
            try:
                yolo = OpenVINOYOLO(config, mock=False)
                yolo.load()
                self.yolo = yolo
                self.selected_model = candidate
                self.selected_device = getattr(yolo, "device", selected_device)
                self.available = True
                self.real_available = True
                self.opened = True
                self.error = note
                return
            except Exception as exc:  # noqa: BLE001 - fallback to next local model
                last_error = f"{candidate}:{type(exc).__name__}:{exc}"
        self.error = last_error or "yolo_load_failed"
        self.available = False
        self.real_available = False

    def run(self) -> None:
        self._load()
        if self.mode == "off":
            while not self.stop_event.is_set():
                time.sleep(0.1)
            return
        if not self.available or self.yolo is None:
            while not self.stop_event.is_set():
                time.sleep(0.1)
            return
        target_interval = 1.0 / self.target_fps
        fps_t = _now()
        fps_count = 0
        while not self.stop_event.is_set():
            now = _now()
            if self.last_infer_start_ts and now - self.last_infer_start_ts < target_interval:
                time.sleep(0.005)
                continue
            ran_any = False
            for cam_name in self._target_camera_names():
                worker = self.camera_workers.get(cam_name)
                if worker is None:
                    continue
                snap = worker.snapshot()
                frame = snap.get("frame")
                frame_count = int(snap.get("frames_seen") or 0)
                if frame is None or frame_count == 0:
                    continue
                if frame_count == self.last_frame_counts.get(cam_name):
                    continue
                if frame_count % self.every_n != 0:
                    continue
                self.last_frame_counts[cam_name] = frame_count
                t0 = _now()
                self.last_infer_start_ts = t0
                try:
                    detections = self.yolo.infer(frame)
                    latency_ms = (_now() - t0) * 1000.0
                    model_latency = getattr(self.yolo, "last_inference_ms", None)
                    if model_latency is not None:
                        latency_ms = float(model_latency)
                    with self.lock:
                        self.detections_by_camera[cam_name] = list(detections)
                        self.last_latency_ms = latency_ms
                        self.infer_count += 1
                        self.total_detections = sum(len(v) for v in self.detections_by_camera.values())
                        self.last_infer_ts = _now()
                        self.error = ""
                    fps_count += 1
                    ran_any = True
                except Exception as exc:  # noqa: BLE001 - keep UI alive
                    with self.lock:
                        self.error = f"yolo_infer_failed:{type(exc).__name__}:{exc}"
                    time.sleep(0.05)
            now = _now()
            if now - fps_t >= 1.0:
                with self.lock:
                    self.fps = fps_count / max(now - fps_t, 1e-6)
                fps_t = now
                fps_count = 0
            if not ran_any:
                time.sleep(0.01)

    def snapshot(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "mode": self.mode,
                "opened": self.opened,
                "available": self.available,
                "real_available": self.real_available,
                "error": self.error,
                "selected_device": self.selected_device,
                "available_devices": list(self.available_devices),
                "selected_model": self.selected_model,
                "detections_by_camera": {k: list(v) for k, v in self.detections_by_camera.items()},
                "detections_count": self.total_detections,
                "fps": self.fps,
                "latency_ms": self.last_latency_ms,
                "infer_count": self.infer_count,
                "every_n": self.every_n,
                "target_fps": self.target_fps,
                "class_profile": self.class_profile,
                "confidence_threshold": self.conf,
                "input_size": 640,
                "nms_iou": 0.45,
                "skip_if_busy": self.skip_if_busy,
                "max_detection_age_ms": self.max_detection_age_ms,
                "last_infer_age_ms": _age_ms(self.last_infer_ts),
                "detections_stale": bool((_age_ms(self.last_infer_ts) or 0) > self.max_detection_age_ms),
            }


class RC8Pipeline:
    """Container that owns all RC8 live workers."""

    def __init__(self, args: Any) -> None:
        self.args = args
        self.camera_workers: Dict[str, CameraCaptureWorker] = {}
        if getattr(args, "enable_cameras", False):
            self.camera_workers = {
                "front_main": CameraCaptureWorker("front_main", getattr(args, "front")),
                "rear_left": CameraCaptureWorker("rear_left", getattr(args, "left")),
                "rear_right": CameraCaptureWorker("rear_right", getattr(args, "right")),
            }
        self.lidar_worker: Optional[LidarWorker] = None
        if getattr(args, "enable_lidar", False):
            self.lidar_worker = LidarWorker(getattr(args, "lidar_port"), int(getattr(args, "lidar_baud")))
        self.h30_worker: Optional[H30Worker] = None
        h30_enabled = bool(
            getattr(args, "enable_h30_ui", False)
            or getattr(args, "enable_h30_record", False)
            or getattr(args, "enable_h30_shadow_risk", False)
            or getattr(args, "enable_h30_fusion", False)
        )
        if h30_enabled:
            self.h30_worker = H30Worker(
                port=getattr(args, "h30_port"),
                baud=int(getattr(args, "h30_baud")),
                warn_deg=float(getattr(args, "h30_warn_deg", 25.0)),
                danger_deg=float(getattr(args, "h30_danger_deg", 45.0)),
                debounce_seconds=float(getattr(args, "h30_debounce_seconds", 0.5)),
                fusion_allowed=bool(getattr(args, "enable_h30_fusion", False)),
                alert_allowed=False,
            )
        self.g60_worker: Optional[G60Worker] = None
        g60_enabled = bool(
            getattr(args, "enable_g60_ui", False)
            or getattr(args, "enable_g60_record", False)
            or getattr(args, "enable_g60_shadow_context", False)
            or getattr(args, "enable_g60_fusion", False)
        )
        if g60_enabled:
            self.g60_worker = G60Worker(
                port=getattr(args, "g60_port"),
                baud=int(getattr(args, "g60_baud")),
                stale_seconds=float(getattr(args, "g60_stale_seconds", 3.0)),
                min_satellites=int(getattr(args, "g60_min_satellites", 4)),
                max_hdop=float(getattr(args, "g60_max_hdop", 4.0)),
                context_enabled=bool(getattr(args, "enable_g60_shadow_context", False) or getattr(args, "enable_g60_fusion", False)),
                fusion_allowed=bool(getattr(args, "enable_g60_fusion", False)),
                alert_allowed=False,
            )
        self.yolo_worker = YoloWorker(
            mode=getattr(args, "yolo_mode", "off"),
            camera_workers=self.camera_workers,
            camera_selector=getattr(args, "yolo_cameras", "front"),
            device=getattr(args, "yolo_device", "AUTO"),
            model_path=getattr(args, "yolo_model", None),
            prefer_int8=bool(getattr(args, "prefer_int8", False)),
            class_profile=getattr(args, "class_profile", "safety"),
            conf=float(getattr(args, "det_thres", 0.35)),
            every_n=int(getattr(args, "yolo_every_n", 3)),
            target_fps=float(getattr(args, "yolo_target_fps", 5.0)),
        )
        self.workers: List[StoppableWorker] = [*self.camera_workers.values()]
        if self.lidar_worker:
            self.workers.append(self.lidar_worker)
        if self.h30_worker:
            self.workers.append(self.h30_worker)
        if self.g60_worker:
            self.workers.append(self.g60_worker)
        self.workers.append(self.yolo_worker)

    def start(self) -> None:
        for worker in self.workers:
            worker.start()

    def stop(self) -> None:
        for worker in self.workers:
            worker.stop()
        for worker in self.workers:
            worker.join(timeout=2.0)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "cameras": {name: worker.snapshot() for name, worker in self.camera_workers.items()},
            "lidar": self.lidar_worker.snapshot() if self.lidar_worker else {"opened": False, "status": "OFF"},
            "h30": self.h30_worker.snapshot() if self.h30_worker else {"opened": False, "pose_status": "OFF", "yaw_display_only": True},
            "g60": self.g60_worker.snapshot() if self.g60_worker else {"opened": False, "status_text": "OFF", "course_display_only": True, "no_fix_no_risk": True},
            "yolo": self.yolo_worker.snapshot(),
        }
