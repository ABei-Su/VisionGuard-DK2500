from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any
import logging
import os
import math
import time

import numpy as np

from visionguard.types import CameraFrame


LOGGER = logging.getLogger(__name__)


class USBCamera:
    def __init__(self, name: str, config: dict[str, Any], mock: bool | None = None) -> None:
        self.name = name
        self.config = config
        self.mode = str(config.get("mode", "mock" if mock else "real")).lower()
        self.mock = bool(mock if mock is not None else self.mode == "mock")
        self.capture: Any | None = None
        self.mock_capture: Any | None = None
        self._released = False
        self.start_s = time.time()
        self.frame_index = 0
        self.source = str(config.get("logical_name") or config.get("device") or name)
        self.width = int(config.get("width", 1280))
        self.height = int(config.get("height", 720))
        self.fps = float(config.get("fps", 30))

    def open(self) -> None:
        if self.mock:
            self._open_mock_video_if_configured()
            LOGGER.info("Camera %s opened in mock mode", self.name)
            return

        cv2 = _import_cv2()
        device = str(self.config.get("device", "0"))
        source: int | str = int(device) if device.isdigit() else device
        LOGGER.info("Opening real camera %s from %s", self.name, source)
        cap = cv2.VideoCapture(source)
        if not cap.isOpened():
            LOGGER.warning("Camera %s unavailable at %s; falling back to mock frames", self.name, source)
            self.mock = True
            self._open_mock_video_if_configured()
            return
        self._apply_settings(cap)
        self.capture = cap
        self._released = False

    def read(self) -> CameraFrame:
        if self.capture is None and not self.mock:
            self.open()
        if self.mock:
            frame = self._read_mock_frame()
        else:
            ok, frame = self.capture.read()
            if not ok or frame is None:
                LOGGER.warning("Camera %s read failed; using mock frame for this cycle", self.name)
                frame = self._generate_mock_frame()
        self.frame_index += 1
        height, width = frame.shape[:2]
        return CameraFrame(
            source=self.source,
            frame=frame,
            timestamp=time.time(),
            width=width,
            height=height,
            fps=self.fps,
        )

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        capture = self.capture
        mock_capture = self.mock_capture
        self.capture = None
        self.mock_capture = None
        self._release_capture("real", capture)
        self._release_capture("mock", mock_capture)

    def _release_capture(self, label: str, cap: Any | None) -> None:
        if cap is None:
            return
        try:
            with _suppress_native_stderr():
                cap.release()
        except Exception as exc:
            LOGGER.debug("Ignoring %s camera %s release error: %s", label, self.name, exc)

    def close(self) -> None:
        self.release()

    def _apply_settings(self, cap: Any) -> None:
        cv2 = _import_cv2()
        fourcc = str(self.config.get("fourcc", "MJPG")).upper()
        if len(fourcc) >= 4:
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*fourcc[:4]))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        cap.set(cv2.CAP_PROP_FPS, self.fps)

    def _open_mock_video_if_configured(self) -> None:
        mock_path = str(self.config.get("mock_video_path", "") or "")
        if not mock_path:
            return
        path = Path(mock_path)
        if not path.exists():
            LOGGER.warning("Mock video for %s not found: %s", self.name, path)
            return
        cv2 = _import_cv2()
        cap = cv2.VideoCapture(str(path))
        if cap.isOpened():
            self.mock_capture = cap
            self._released = False
            LOGGER.info("Camera %s using mock video %s", self.name, path)

    def _read_mock_frame(self) -> np.ndarray:
        if self.mock_capture is not None:
            ok, frame = self.mock_capture.read()
            if ok and frame is not None:
                return _resize(frame, self.width, self.height)
            self.mock_capture.set(_import_cv2().CAP_PROP_POS_FRAMES, 0)
        return self._generate_mock_frame()

    def _generate_mock_frame(self) -> np.ndarray:
        cv2 = _import_cv2()
        t = time.time() - self.start_s
        width, height = self.width, self.height
        frame = np.zeros((height, width, 3), dtype=np.uint8)

        is_front = self.name == "front_main"
        is_left = self.name == "rear_left"
        sky_color = (45, 60, 78) if is_front else (55, 46, 64)
        road_color = (42, 45, 48) if is_front else (36, 42, 46)
        frame[: height // 2, :] = sky_color
        frame[height // 2 :, :] = road_color

        horizon = int(height * (0.48 if is_front else 0.42))
        cv2.rectangle(frame, (0, horizon - 4), (width, horizon + 4), (80, 92, 96), -1)

        lane_color = (235, 235, 215) if is_front else (210, 225, 245)
        offset = int(math.sin(t * 0.9) * width * 0.03)
        for side in (-1, 1):
            bottom_x = width // 2 + side * int(width * 0.30) + offset
            top_x = width // 2 + side * int(width * 0.06) + offset // 3
            cv2.line(frame, (bottom_x, height), (top_x, horizon), lane_color, max(2, width // 180))

        for y in range(horizon + 20, height, max(28, height // 12)):
            scale = (y - horizon) / max(1, height - horizon)
            dash_w = int(8 + 42 * scale)
            dash_h = int(18 + 52 * scale)
            x = width // 2 + offset // 2
            cv2.rectangle(frame, (x - dash_w // 2, y), (x + dash_w // 2, min(height, y + dash_h)), lane_color, -1)

        if is_front:
            distance = 6.0 - 4.5 * ((math.sin(t * 0.45) + 1.0) / 2.0)
            box_w = int(width * (0.07 + (6.0 - distance) * 0.018))
            box_h = int(height * (0.12 + (6.0 - distance) * 0.035))
            cx = int(width * (0.58 + 0.12 * math.sin(t * 0.55)))
            cy = int(horizon + (height - horizon) * (0.35 + (6.0 - distance) * 0.06))
            label = "person"
            color = (40, 210, 255)
        else:
            distance = 3.5 + 1.2 * math.sin(t * 0.8)
            box_w = int(width * 0.20)
            box_h = int(height * 0.16)
            cx = int(width * ((0.36 if is_left else 0.64) + 0.18 * math.sin(t * 0.7)))
            cy = int(height * 0.63)
            label = "rear left car" if is_left else "rear right car"
            color = (255, 190, 60)

        x1 = max(0, cx - box_w // 2)
        y1 = max(0, cy - box_h // 2)
        x2 = min(width - 1, cx + box_w // 2)
        y2 = min(height - 1, cy + box_h // 2)
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
        cv2.putText(frame, f"{label} {distance:.1f}m", (x1, max(28, y1 - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2, cv2.LINE_AA)
        cv2.putText(frame, self.source, (24, 42), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (230, 235, 238), 2, cv2.LINE_AA)
        cv2.putText(frame, "MOCK", (width - 130, 42), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (120, 220, 120), 2, cv2.LINE_AA)
        return frame

    def __enter__(self) -> "USBCamera":
        self.open()
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.release()



@contextmanager
def _suppress_native_stderr():
    """Temporarily hide noisy native OpenCV/V4L2 shutdown messages."""
    devnull_fd = None
    saved_fd = None
    try:
        saved_fd = os.dup(2)
        devnull_fd = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull_fd, 2)
        yield
    finally:
        if saved_fd is not None:
            os.dup2(saved_fd, 2)
            os.close(saved_fd)
        if devnull_fd is not None:
            os.close(devnull_fd)

def _resize(frame: np.ndarray, width: int, height: int) -> np.ndarray:
    cv2 = _import_cv2()
    return cv2.resize(frame, (width, height))


def _import_cv2() -> Any:
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("opencv-python is required for camera operations") from exc
    return cv2



def open_configured_cameras(
    cameras_config: dict[str, dict[str, Any]],
    names: tuple[str, ...] | list[str] | None = None,
    force_mock: bool | None = None,
) -> dict[str, USBCamera]:
    selected_names = list(names) if names is not None else list(cameras_config.keys())
    cameras: dict[str, USBCamera] = {}
    for name in selected_names:
        if name not in cameras_config:
            raise KeyError(f"Camera config not found: {name}")
        config = cameras_config[name]
        mock = force_mock if force_mock is not None else str(config.get("mode", "mock")).lower() == "mock"
        camera = USBCamera(name, config, mock=mock)
        camera.open()
        cameras[name] = camera
    return cameras


def list_available_cameras(max_index: int = 8) -> list[int]:
    cv2 = _import_cv2()
    available: list[int] = []
    for index in range(max_index + 1):
        cap = cv2.VideoCapture(index)
        if cap.isOpened():
            available.append(index)
        cap.release()
    return available
