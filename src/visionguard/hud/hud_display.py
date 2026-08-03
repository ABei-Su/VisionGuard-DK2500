from __future__ import annotations

from typing import Any
import logging
import os
import sys

import numpy as np

from visionguard.types import CameraFrame, Detection, SystemState


LOGGER = logging.getLogger(__name__)
RISK_COLORS = {
    "SAFE": (70, 220, 90),
    "NOTICE": (255, 160, 40),
    "WARNING": (0, 220, 255),
    "DANGER": (40, 40, 230),
}
PANEL_BG = (18, 22, 26)
TEXT = (230, 238, 242)
MUTED = (150, 165, 176)


class HUDDisplay:
    def __init__(self, config: dict[str, Any], mock: bool | None = None) -> None:
        self.config = config
        self.enabled = bool(config.get("enabled", True))
        self.width = int(config.get("width", 1280))
        self.height = int(config.get("height", 720))
        self.fullscreen = bool(config.get("fullscreen", False))
        self.show_fps = bool(config.get("show_fps", True))
        self.window_name = str(config.get("window_name", "VisionGuard HUD"))
        self.mock = bool(mock if mock is not None else config.get("mock_background", True))
        self.module_modes = {str(k): str(v).upper() for k, v in config.get("module_modes", {}).items()}
        self.camera_devices = {str(k): str(v) for k, v in config.get("camera_devices", {}).items()}
        self.camera_layout_debug = bool(config.get("camera_layout_debug", False))
        self._window_ready = False

    def render(
        self,
        state: SystemState,
        front_main_frame: CameraFrame | None = None,
        rear_left_frame: CameraFrame | None = None,
        rear_right_frame: CameraFrame | None = None,
    ) -> np.ndarray:
        cv2 = _import_cv2()
        canvas = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        canvas[:, :, :] = (10, 14, 18)
        if self.camera_layout_debug:
            return self._render_camera_layout_debug(state, front_main_frame, rear_left_frame, rear_right_frame, canvas)

        risk = _risk_level(state)
        color = RISK_COLORS.get(risk, TEXT)

        top_h = max(58, int(self.height * 0.085))
        left_w = max(210, int(self.width * 0.18))
        right_w = max(300, int(self.width * 0.25))
        gap = 14
        cam_x = left_w + gap
        cam_y = top_h + gap
        cam_w = self.width - left_w - right_w - gap * 2
        cam_h = self.height - top_h - gap * 2

        self._draw_top_bar(canvas, state, color, top_h)
        self._draw_main_camera(canvas, state, front_main_frame, cam_x, cam_y, cam_w, cam_h)
        self._draw_left_panel(canvas, state, 0, top_h, left_w, self.height - top_h)
        self._draw_right_panel(canvas, state, rear_left_frame, rear_right_frame, self.width - right_w, top_h, right_w, self.height - top_h)
        self._draw_center_cue(canvas, state, cam_x, cam_y, cam_w, cam_h)

        if risk == "DANGER":
            thickness = max(8, self.width // 120)
            cv2.rectangle(canvas, (thickness // 2, thickness // 2), (self.width - thickness // 2 - 1, self.height - thickness // 2 - 1), color, thickness)
            cv2.rectangle(canvas, (cam_x, cam_y), (cam_x + cam_w, cam_y + cam_h), color, 4)
        return canvas

    def show(
        self,
        state: SystemState,
        front_main_frame: CameraFrame | None = None,
        rear_left_frame: CameraFrame | None = None,
        rear_right_frame: CameraFrame | None = None,
        delay_ms: int = 1,
    ) -> bool:
        frame = self.render(state, front_main_frame, rear_left_frame, rear_right_frame)
        if not self.enabled:
            return True
        if not _display_available():
            LOGGER.warning("No graphical DISPLAY detected; HUD window disabled for this run")
            self.enabled = False
            return True
        cv2 = _import_cv2()
        try:
            if not self._window_ready:
                cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
                if self.fullscreen:
                    cv2.setWindowProperty(self.window_name, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
                self._window_ready = True
            cv2.imshow(self.window_name, frame)
            key = cv2.waitKey(max(1, delay_ms)) & 0xFF
            if key in (ord("q"), ord("Q"), 27):
                return False
            return True
        except Exception as exc:
            LOGGER.warning("HUD display unavailable: %s; disabling HUD window", exc)
            self.enabled = False
            return True

    def close(self) -> None:
        if self._window_ready:
            try:
                _import_cv2().destroyAllWindows()
            except Exception:
                pass
            self._window_ready = False


    def _render_camera_layout_debug(
        self,
        state: SystemState,
        front_main_frame: CameraFrame | None,
        rear_left_frame: CameraFrame | None,
        rear_right_frame: CameraFrame | None,
        canvas: np.ndarray,
    ) -> np.ndarray:
        cv2 = _import_cv2()
        margin = 12
        top_h = 54
        bottom_h = 44
        cv2.rectangle(canvas, (0, 0), (self.width, top_h), (16, 20, 24), -1)
        self._text(canvas, "VisionGuard Camera Layout Debug", (20, 36), 0.9, TEXT, 2)
        self._text(canvas, "q / Q / Esc exit", (self.width - 190, 36), 0.55, MUTED, 1)

        usable_h = self.height - top_h - bottom_h - margin * 3
        main_w = int(self.width * 0.64)
        main_h = usable_h
        side_w = self.width - main_w - margin * 3
        side_h = (usable_h - margin) // 2
        x_main = margin
        y_main = top_h + margin
        x_side = x_main + main_w + margin
        y_side_top = y_main
        y_side_bottom = y_main + side_h + margin

        self._draw_debug_camera_view(canvas, front_main_frame, "front_main", x_main, y_main, main_w, main_h, primary=True)
        self._draw_debug_camera_view(canvas, rear_left_frame, "rear_left", x_side, y_side_top, side_w, side_h, primary=False)
        self._draw_debug_camera_view(canvas, rear_right_frame, "rear_right", x_side, y_side_bottom, side_w, side_h, primary=False)

        y_bottom = self.height - bottom_h
        cv2.rectangle(canvas, (0, y_bottom), (self.width, self.height), (16, 20, 24), -1)
        status = (
            f"RISK {state.risk_level}   "
            f"TOF {_tof_text(state)}   "
            f"TTC {_ttc_text(state)}   "
            f"YOLO {self._mode('yolo')}   "
            f"IMU {self._mode('imu')}"
        )
        self._text(canvas, status, (20, y_bottom + 30), 0.62, TEXT, 1)
        return canvas

    def _draw_debug_camera_view(
        self,
        canvas: np.ndarray,
        frame: CameraFrame | None,
        key: str,
        x: int,
        y: int,
        w: int,
        h: int,
        primary: bool,
    ) -> None:
        cv2 = _import_cv2()
        if frame is None:
            image = np.zeros((h, w, 3), dtype=np.uint8)
            image[:, :, :] = (0, 0, 0)
            self._text(image, "NO FRAME", (max(20, w // 2 - 120), max(60, h // 2)), 1.2 if primary else 0.8, (80, 80, 230), 3)
        else:
            image = cv2.resize(frame.frame, (w, h))
        canvas[y : y + h, x : x + w] = image

        mode = self._mode(key)
        device = self.camera_devices.get(key, "")
        color = (70, 220, 90) if mode == "REAL" else (0, 220, 255) if mode == "MOCK" else MUTED
        border = 4 if primary else 3
        cv2.rectangle(canvas, (x, y), (x + w, y + h), color, border)

        label = f"{key.upper()} [{mode}] {device}".rstrip()
        label_h = 48 if primary else 38
        cv2.rectangle(canvas, (x, y), (x + w, y + label_h), (8, 12, 16), -1)
        self._text(canvas, label, (x + 14, y + label_h - 13), 0.92 if primary else 0.66, color, 2)

        if mode == "MOCK":
            self._text(
                canvas,
                "MOCK CAMERA",
                (x + max(20, int(w * 0.20)), y + max(80, int(h * 0.55))),
                1.5 if primary else 0.95,
                (0, 220, 255),
                3,
            )

    def _draw_top_bar(self, canvas: np.ndarray, state: SystemState, color: tuple[int, int, int], top_h: int) -> None:
        cv2 = _import_cv2()
        cv2.rectangle(canvas, (0, 0), (self.width, top_h), (16, 20, 24), -1)
        cv2.rectangle(canvas, (0, top_h - 4), (self.width, top_h), color, -1)
        self._text(canvas, "VisionGuard", (24, int(top_h * 0.62)), 1.0, TEXT, 2)
        badge_x = 230
        cv2.rectangle(canvas, (badge_x, 14), (badge_x + 170, top_h - 14), color, -1)
        risk = _risk_level(state)
        self._text(canvas, risk, (badge_x + 16, int(top_h * 0.64)), 0.82, (8, 12, 16), 2)
        self._text(canvas, _fusion_reason(state)[:72], (430, int(top_h * 0.62)), 0.58, (220, 228, 232), 1)
        if self.show_fps:
            self._text(canvas, f"FPS {state.fps:.1f}", (self.width - 138, int(top_h * 0.62)), 0.68, TEXT, 2)

    def _draw_main_camera(self, canvas: np.ndarray, state: SystemState, frame: CameraFrame | None, x: int, y: int, w: int, h: int) -> None:
        cv2 = _import_cv2()
        image = frame.frame if frame is not None else self._blank_camera("front_main", w, h)
        image = cv2.resize(image, (w, h))
        canvas[y : y + h, x : x + w] = image
        cv2.rectangle(canvas, (x, y), (x + w, y + h), (70, 82, 92), 2)
        source = frame.source if frame is not None else "front_main"
        self._text(canvas, f"{source} [{self._mode('front_main')}]", (x + 16, y + 30), 0.65, TEXT, 2)
        self._draw_detections(canvas, state.detections, x, y, w, h, frame)
        self._draw_lane_overlay(canvas, x, y, w, h)

    def _draw_left_panel(self, canvas: np.ndarray, state: SystemState, x: int, y: int, w: int, h: int) -> None:
        cv2 = _import_cv2()
        cv2.rectangle(canvas, (x, y), (x + w, y + h), PANEL_BG, -1)
        self._text(canvas, f"IMU [{self._mode('imu')}]", (x + 18, y + 34), 0.66, MUTED, 1)
        rows = [("YAW", 0.0), ("PITCH", 0.0), ("ROLL", 0.0)]
        if state.imu:
            rows = [("YAW", state.imu.yaw), ("PITCH", state.imu.pitch), ("ROLL", state.imu.roll)]
        yy = y + 80
        for label, value in rows:
            self._text(canvas, label, (x + 20, yy), 0.62, MUTED, 1)
            self._text(canvas, f"{value:+06.1f}", (x + 92, yy), 0.74, TEXT, 2)
            self._draw_bar(canvas, x + 20, yy + 16, w - 40, 12, value, -90.0, 90.0)
            yy += 78
        self._text(canvas, "RIDING MODE", (x + 18, yy + 20), 0.62, MUTED, 1)
        mode = "rear aware" if state.radar and state.radar.human_present else "cruise"
        self._text(canvas, mode.upper(), (x + 18, yy + 54), 0.82, TEXT, 2)

    def _draw_right_panel(
        self,
        canvas: np.ndarray,
        state: SystemState,
        rear_left_frame: CameraFrame | None,
        rear_right_frame: CameraFrame | None,
        x: int,
        y: int,
        w: int,
        h: int,
    ) -> None:
        cv2 = _import_cv2()
        cv2.rectangle(canvas, (x, y), (x + w, y + h), PANEL_BG, -1)
        tile_w = w - 28
        tile_h = int(h * 0.20)
        yy = y + 14
        self._draw_camera_tile(canvas, rear_left_frame, "rear_left", x + 14, yy, tile_w, tile_h)
        yy += tile_h + 12
        self._draw_camera_tile(canvas, rear_right_frame, "rear_right", x + 14, yy, tile_w, tile_h)
        yy += tile_h + 34
        lidar_summary = _extra(state, "lidar_summary")
        alert_command = _extra(state, "alert_command")
        spatial = _extra(state, "spatial_awareness")
        rows = [
            (f"TOF [{self._mode('tof')}]", _tof_text(state)),
            (f"TTC [{self._mode('tof')}]", _ttc_text(state)),
            (f"RADAR [{self._mode('radar')}]", _radar_text(state)),
            (f"VOICE [{self._mode('voice')}]", _voice_text(state)),
            (f"YOLO [{self._mode('yolo')}]", f"{len(state.detections)} target(s)"),
            (f"LIDAR [{self._mode('lidar')}]", _lidar_text(lidar_summary)),
            (f"ALERT [{self._mode('alert')}]", _alert_text(alert_command)),
            ("FUSION", _fusion_text(spatial)),
        ]
        max_rows_y = y + h - 280
        for label, value in rows:
            if yy > max_rows_y:
                break
            self._text(canvas, label, (x + 18, yy), 0.45, MUTED, 1)
            for idx, line in enumerate(_wrap(value, 18)[:2]):
                self._text(canvas, line, (x + 136, yy + idx * 17), 0.47, TEXT, 1)
            yy += 32
        mini_y = max(yy + 6, y + h - 258)
        self._draw_lidar_minimap(canvas, state, x + 18, mini_y, w - 36, 118)
        self._draw_module_status(canvas, x + 18, y + h - 124, w - 36)

    def _draw_camera_tile(self, canvas: np.ndarray, frame: CameraFrame | None, key: str, x: int, y: int, w: int, h: int) -> None:
        cv2 = _import_cv2()
        image = frame.frame if frame is not None else self._blank_camera(key, w, h)
        image = cv2.resize(image, (w, h))
        canvas[y : y + h, x : x + w] = image
        cv2.rectangle(canvas, (x, y), (x + w, y + h), (85, 96, 108), 2)
        source = frame.source if frame is not None else key
        self._text(canvas, f"{source} [{self._mode(key)}]", (x + 10, y + 26), 0.54, TEXT, 1)

    def _draw_center_cue(self, canvas: np.ndarray, state: SystemState, x: int, y: int, w: int, h: int) -> None:
        cv2 = _import_cv2()
        risk = _risk_level(state)
        color = RISK_COLORS.get(risk, TEXT)
        cx = x + w // 2
        cy = y + int(h * 0.18)
        if risk == "DANGER":
            cv2.rectangle(canvas, (cx - 160, cy - 42), (cx + 160, cy + 42), color, -1)
            self._text(canvas, _action_text(state, "BRAKE"), (cx - 134, cy + 10), 0.82, (8, 10, 12), 2)
            return
        if risk == "WARNING":
            cv2.rectangle(canvas, (cx - 130, cy - 36), (cx + 130, cy + 36), color, 3)
            self._text(canvas, _action_text(state, "CAUTION"), (cx - 70, cy + 10), 0.9, color, 2)
            return
        direction = "STRAIGHT"
        if state.voice and state.voice.command in {"left", "right", "rear_view"}:
            direction = state.voice.command.upper()
        self._draw_arrow(canvas, cx, cy, direction, color)

    def _draw_arrow(self, canvas: np.ndarray, cx: int, cy: int, direction: str, color: tuple[int, int, int]) -> None:
        cv2 = _import_cv2()
        if direction == "LEFT":
            pts = np.array([[cx - 80, cy], [cx - 20, cy - 38], [cx - 20, cy - 14], [cx + 74, cy - 14], [cx + 74, cy + 14], [cx - 20, cy + 14], [cx - 20, cy + 38]], np.int32)
        elif direction == "RIGHT":
            pts = np.array([[cx + 80, cy], [cx + 20, cy - 38], [cx + 20, cy - 14], [cx - 74, cy - 14], [cx - 74, cy + 14], [cx + 20, cy + 14], [cx + 20, cy + 38]], np.int32)
        elif direction == "REAR_VIEW":
            pts = np.array([[cx, cy + 54], [cx - 44, cy - 22], [cx - 14, cy - 18], [cx - 14, cy - 62], [cx + 14, cy - 62], [cx + 14, cy - 18], [cx + 44, cy - 22]], np.int32)
        else:
            pts = np.array([[cx, cy - 60], [cx - 42, cy], [cx - 14, cy], [cx - 14, cy + 60], [cx + 14, cy + 60], [cx + 14, cy], [cx + 42, cy]], np.int32)
        cv2.fillPoly(canvas, [pts], color)

    def _draw_lane_overlay(self, canvas: np.ndarray, x: int, y: int, w: int, h: int) -> None:
        cv2 = _import_cv2()
        color = (80, 220, 180)
        cv2.line(canvas, (x + int(w * 0.38), y + h), (x + int(w * 0.48), y + int(h * 0.58)), color, 1)
        cv2.line(canvas, (x + int(w * 0.62), y + h), (x + int(w * 0.52), y + int(h * 0.58)), color, 1)

    def _draw_detections(self, canvas: np.ndarray, detections: list[Detection], x0: int, y0: int, draw_w: int, draw_h: int, frame: CameraFrame | None) -> None:
        cv2 = _import_cv2()
        source_w = frame.width if frame is not None else draw_w
        source_h = frame.height if frame is not None else draw_h
        sx = draw_w / max(1, source_w)
        sy = draw_h / max(1, source_h)
        for det in detections:
            x1 = int(x0 + det.x1 * sx)
            y1 = int(y0 + det.y1 * sy)
            x2 = int(x0 + det.x2 * sx)
            y2 = int(y0 + det.y2 * sy)
            color = (0, 220, 255) if det.distance_m and det.distance_m < 3.0 else (80, 230, 120)
            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)
            dist = "" if det.distance_m is None else f" {det.distance_m:.1f}m"
            prefix = "MOCK " if self._mode("yolo") == "MOCK" else ""
            label = f"{prefix}{det.class_name}{dist} {det.confidence:.2f}"
            cv2.rectangle(canvas, (x1, max(0, y1 - 24)), (x1 + min(280, 10 + len(label) * 11), y1), (10, 14, 18), -1)
            self._text(canvas, label, (x1 + 4, max(18, y1 - 6)), 0.52, color, 1)

    def _draw_lidar_minimap(self, canvas: np.ndarray, state: SystemState, x: int, y: int, w: int, h: int) -> None:
        cv2 = _import_cv2()
        cv2.rectangle(canvas, (x, y), (x + w, y + h), (10, 14, 18), -1)
        cv2.rectangle(canvas, (x, y), (x + w, y + h), (54, 62, 70), 1)
        self._text(canvas, "LIDAR MAP", (x + 8, y + 18), 0.42, MUTED, 1)
        scan = _extra(state, "lidar_scan")
        summary = _extra(state, "lidar_summary")
        cx = x + w // 2
        cy = y + h // 2 + 8
        radius = max(26, min(w, h) // 2 - 14)
        cv2.circle(canvas, (cx, cy), radius, (48, 58, 64), 1)
        cv2.line(canvas, (cx, cy - radius), (cx, cy + radius), (42, 50, 56), 1)
        cv2.line(canvas, (cx - radius, cy), (cx + radius, cy), (42, 50, 56), 1)
        self._text(canvas, "F", (cx - 5, cy - radius - 3), 0.38, MUTED, 1)
        if scan is None or not getattr(scan, "points", None):
            self._text(canvas, "NO LIDAR", (x + 18, y + h - 18), 0.48, (80, 80, 230), 1)
            return
        max_range = 8.0
        points = [p for p in scan.points if getattr(p, "valid", False) and getattr(p, "distance_m", 0.0) > 0.0]
        step = max(1, len(points) // 120)
        for point in points[::step]:
            dist = min(max_range, float(point.distance_m))
            angle = float(point.angle_deg)
            px = int(cx + np.sin(np.radians(angle)) * radius * dist / max_range)
            py = int(cy - np.cos(np.radians(angle)) * radius * dist / max_range)
            color = (0, 220, 255) if dist < 2.0 else (90, 210, 140)
            cv2.circle(canvas, (px, py), 1, color, -1)
        if summary is not None and getattr(summary, "nearest_angle_deg", None) is not None and getattr(summary, "nearest_distance_m", None) is not None:
            dist = min(max_range, float(summary.nearest_distance_m))
            angle = float(summary.nearest_angle_deg)
            px = int(cx + np.sin(np.radians(angle)) * radius * dist / max_range)
            py = int(cy - np.cos(np.radians(angle)) * radius * dist / max_range)
            cv2.circle(canvas, (px, py), 5, (40, 40, 230), 2)

    def _draw_module_status(self, canvas: np.ndarray, x: int, y: int, w: int) -> None:
        self._text(canvas, "MODULE STATUS", (x, y), 0.48, MUTED, 1)
        rows = [
            ("FRONT_MAIN", "front_main"),
            ("REAR_LEFT", "rear_left"),
            ("REAR_RIGHT", "rear_right"),
            ("IMU", "imu"),
            ("LIDAR", "lidar"),
            ("ALERT", "alert"),
            ("TOF", "tof"),
            ("RADAR", "radar"),
            ("VOICE", "voice"),
            ("YOLO", "yolo"),
        ]
        col_w = max(120, w // 2)
        for idx, (label, key) in enumerate(rows):
            mode = self._mode(key)
            color = (70, 220, 90) if mode == "REAL" else (0, 220, 255) if mode == "MOCK" else MUTED
            col = idx % 2
            row = idx // 2
            self._text(canvas, f"{label}: {mode}", (x + col * col_w, y + 22 + row * 18), 0.36, color, 1)

    def _mode(self, key: str) -> str:
        return self.module_modes.get(key, "UNKNOWN")

    def _draw_bar(self, canvas: np.ndarray, x: int, y: int, w: int, h: int, value: float, min_value: float, max_value: float) -> None:
        cv2 = _import_cv2()
        cv2.rectangle(canvas, (x, y), (x + w, y + h), (48, 56, 64), -1)
        ratio = (value - min_value) / max(1e-6, max_value - min_value)
        marker = int(x + max(0.0, min(1.0, ratio)) * w)
        cv2.line(canvas, (x + w // 2, y - 2), (x + w // 2, y + h + 2), (120, 132, 142), 1)
        cv2.rectangle(canvas, (marker - 3, y - 3), (marker + 3, y + h + 3), (90, 220, 250), -1)

    def _blank_camera(self, label: str, width: int | None = None, height: int | None = None) -> np.ndarray:
        w = width or self.width
        h = height or self.height
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        frame[:, :, :] = (38, 42, 46)
        self._text(frame, f"{label} mock/no signal", (40, 80), 1.0)
        return frame

    def _text(self, image: np.ndarray, text: str, origin: tuple[int, int], scale: float = 0.7, color: tuple[int, int, int] = TEXT, thickness: int = 1) -> None:
        cv2 = _import_cv2()
        cv2.putText(image, text, origin, cv2.FONT_HERSHEY_SIMPLEX, scale, color, thickness, cv2.LINE_AA)




def _risk_level(state: SystemState) -> str:
    spatial = _extra(state, "spatial_awareness")
    return str(getattr(spatial, "stable_risk_level", None) or getattr(spatial, "risk_level", None) or state.risk_level or "SAFE").upper()


def _fusion_reason(state: SystemState) -> str:
    spatial = _extra(state, "spatial_awareness")
    reasons = getattr(spatial, "reasons", None)
    if reasons:
        return "; ".join(str(v) for v in reasons[:2])
    return state.risk_reason


def _fusion_text(spatial: Any) -> str:
    if spatial is None:
        return "score n/a action n/a"
    return f"score {getattr(spatial, 'risk_score', 0):.0f} action {getattr(spatial, 'recommended_action', 'KEEP')}"


def _action_text(state: SystemState, fallback: str) -> str:
    spatial = _extra(state, "spatial_awareness")
    return str(getattr(spatial, "recommended_action", None) or fallback)

def _extra(state: SystemState, key: str) -> Any:
    return (state.extra or {}).get(key)


def _lidar_text(summary: Any) -> str:
    if summary is None:
        return "NO LIDAR"
    nearest = getattr(summary, "nearest_distance_m", None)
    angle = getattr(summary, "nearest_angle_deg", None)
    front = getattr(summary, "front_min_m", None)
    left = getattr(summary, "left_min_m", None)
    right = getattr(summary, "right_min_m", None)
    rear = getattr(summary, "rear_min_m", None)
    if nearest is None:
        return "no valid points"
    zone = getattr(summary, "nearest_zone", None) or "?"
    return f"near {nearest:.2f}m @{angle:.0f} {zone} F{_short(front)} L{_short(left)} R{_short(right)} B{_short(rear)}"


def _alert_text(command: Any) -> str:
    if command is None:
        return "off"
    led = getattr(command, "led_mode", "off")
    sup = " SUP" if getattr(command, "suppressed", False) else ""
    return f"{getattr(command, 'pattern', 'off')} L{getattr(command, 'left_motor_strength', 0):.1f} R{getattr(command, 'right_motor_strength', 0):.1f} B{int(bool(getattr(command, 'buzzer_enabled', False)))} LED:{led}{sup}"


def _short(value: float | None) -> str:
    return "-" if value is None else f"{value:.1f}"

def _tof_text(state: SystemState) -> str:
    if not state.tof or state.tof.distance_m is None:
        return "n/a"
    return f"{state.tof.distance_m:.2f} m"


def _ttc_text(state: SystemState) -> str:
    return "n/a" if state.ttc_s is None else f"{state.ttc_s:.2f} s"


def _voice_text(state: SystemState) -> str:
    return "n/a" if not state.voice or not state.voice.command else f"{state.voice.command} ({state.voice.confidence:.2f})"


def _radar_text(state: SystemState) -> str:
    if not state.radar:
        return "n/a"
    if not state.radar.human_present:
        return "clear"
    parts = []
    if state.radar.moving_target:
        parts.append(f"moving {state.radar.moving_distance_m or 0:.1f}m")
    if state.radar.stationary_target:
        parts.append(f"static {state.radar.stationary_distance_m or 0:.1f}m")
    return ", ".join(parts) or "present"


def _wrap(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        if len(current) + len(word) + 1 > width:
            if current:
                lines.append(current)
            current = word
        else:
            current = word if not current else f"{current} {word}"
    if current:
        lines.append(current)
    return lines or [""]


def _import_cv2() -> Any:
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("opencv-python is required for HUD rendering") from exc
    return cv2


def _display_available() -> bool:
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        return False
    return True
