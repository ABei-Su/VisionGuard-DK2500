"""RC10 product-style OpenCV pages.

The renderer consumes state dictionaries. It is a display layer only and does
not alter sensor data, fusion rules, alerts, or YOLO execution.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore
    np = None  # type: ignore

from .rc10_theme import status_color

PAGES = ["overview", "cameras", "safety", "lidar", "pose", "gnss", "yolo", "health", "recording", "demo"]


def render_product_page(canvas: Any, state: Dict[str, Any], page: str, colors: Dict[str, tuple[int, int, int]]) -> None:
    if cv2 is None:
        return
    page = page if page in PAGES else "overview"
    _draw_background(canvas, colors)
    _draw_header(canvas, state, page, colors)
    body = (32, 106, canvas.shape[1] - 64, canvas.shape[0] - 170)
    {
        "overview": _page_overview,
        "cameras": _page_cameras,
        "safety": _page_safety,
        "lidar": _page_lidar,
        "pose": _page_pose,
        "gnss": _page_gnss,
        "yolo": _page_yolo,
        "health": _page_health,
        "recording": _page_recording,
        "demo": _page_demo,
    }[page](canvas, body, state, colors)
    _draw_footer(canvas, colors)


def _draw_background(canvas: Any, colors: Dict[str, tuple[int, int, int]]) -> None:
    canvas[:] = colors["bg"]
    h, w = canvas.shape[:2]
    for x in range(0, w, 80):
        cv2.line(canvas, (x, 0), (x, h), colors["grid"], 1)
    for y in range(0, h, 80):
        cv2.line(canvas, (0, y), (w, y), colors["grid"], 1)


def _draw_header(canvas: Any, state: Dict[str, Any], page: str, colors: Dict[str, tuple[int, int, int]]) -> None:
    w = canvas.shape[1]
    cv2.rectangle(canvas, (0, 0), (w, 88), colors["panel"], -1)
    cv2.line(canvas, (0, 88), (w, 88), colors["border"], 2)
    _text(canvas, "VisionGuard RC10", (32, 34), 0.95, colors["text"], 2)
    _text(canvas, "Product UI + Web Dashboard", (34, 64), 0.46, colors["muted"], 1)
    title = page.upper()
    _text_center(canvas, title, (w // 2, 46), 1.15, colors["text"], 2)
    mode = str(state.get("mode", "LIVE")).upper()
    _pill(canvas, (w - 610, 24, 116, 38), mode, colors["demo"] if mode == "DEMO" else colors["accent"], colors)
    base = state.get("base_risk", {}).get("status", "UNKNOWN")
    final = state.get("final_risk", {}).get("status", "UNKNOWN")
    _pill(canvas, (w - 482, 24, 148, 38), f"BASE {base}", status_color(base, colors), colors)
    _pill(canvas, (w - 322, 18, 180, 50), f"FINAL {final}", status_color(final, colors), colors, scale=0.62, thick=2)
    _pill(canvas, (w - 130, 24, 96, 38), "REC OFF", colors["off"], colors)


def _draw_footer(canvas: Any, colors: Dict[str, tuple[int, int, int]]) -> None:
    h, w = canvas.shape[:2]
    cv2.rectangle(canvas, (0, h - 48), (w, h), colors["panel"], -1)
    labels = ["1 Overview", "2 Cameras", "3 Safety", "4 LiDAR", "5 Pose", "6 GNSS", "7 YOLO", "8 Health", "9 Rec", "0 Demo"]
    x = 30
    for label in labels:
        _text(canvas, label, (x, h - 18), 0.48, colors["muted"], 1)
        x += 128 if len(label) > 7 else 108
    _text(canvas, "Tab Next | b Back | q Exit | ALERTS OFF", (w - 430, h - 18), 0.48, colors["text"], 1)


def _page_overview(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = rect
    risk = (x, y, int(w * 0.36), int(h * 0.48))
    _card(canvas, risk, "FINAL RISK DECISION", c, status_color(s.get("final_risk", {}).get("status"), c))
    final = s.get("final_risk", {})
    _text(canvas, str(final.get("status", "UNKNOWN")), (risk[0] + 32, risk[1] + 100), 1.85, status_color(final.get("status"), c), 4)
    _text(canvas, f"score {final.get('score', 0):.2f}", (risk[0] + 36, risk[1] + 158), 0.9, c["text"], 2)
    _chips(canvas, (risk[0] + 28, risk[1] + risk[3] - 96, risk[2] - 56, 66), s.get("risk_sources", []), c)

    grid = (x + risk[2] + 24, y, w - risk[2] - 24, risk[3])
    names = [("CAM", _camera_status(s)), ("RADAR", s.get("lidar", {}).get("status", "OFF")), ("IMU", s.get("h30", {}).get("status", "OFF")), ("GNSS", s.get("g60", {}).get("status", "OFF")), ("AI", _yolo_status(s)), ("VOICE", s.get("voice", {}).get("status", "UNKNOWN"))]
    for i, (label, status) in enumerate(names):
        col = i % 3
        row = i // 3
        card = (grid[0] + col * (grid[2] // 3) + 8, grid[1] + row * (grid[3] // 2) + 8, grid[2] // 3 - 16, grid[3] // 2 - 16)
        _card(canvas, card, label, c, status_color(status, c))
        _text(canvas, str(status), (card[0] + 22, card[1] + 86), 0.78, status_color(status, c), 2)

    bottom_y = y + risk[3] + 24
    cols = _cols((x, bottom_y, w, h - risk[3] - 24), 3, 22)
    _card(canvas, cols[0], "LIDAR RADAR", c, status_color(s.get("lidar", {}).get("status"), c))
    _draw_radar(canvas, _inset(cols[0], 22, 56), s, c)
    _card(canvas, cols[1], "H30 POSE", c, c["info"])
    _draw_attitude(canvas, _inset(cols[1], 28, 62), s, c)
    _card(canvas, cols[2], "G60 GNSS", c, status_color(s.get("g60", {}).get("status"), c))
    _draw_gnss_map(canvas, _inset(cols[2], 22, 56), s, c)


def _page_cameras(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = rect
    left = (x, y, int(w * 0.70), h)
    right = (x + left[2] + 24, y, w - left[2] - 24, h)
    _camera_panel(canvas, left, "FRONT_MAIN", s, "front_main", c, big=True)
    rows = _rows(right, 3, 18)
    _camera_panel(canvas, rows[0], "REAR_LEFT", s, "rear_left", c)
    _camera_panel(canvas, rows[1], "REAR_RIGHT", s, "rear_right", c)
    yolo = s.get("yolo", {})
    _card(canvas, rows[2], "YOLO STATUS", c, status_color(_yolo_status(s), c))
    _text(canvas, f"{str(yolo.get('mode', 'off')).upper()} device={yolo.get('device', 'AUTO')}", (rows[2][0] + 24, rows[2][1] + 76), 0.72, c["text"], 2)
    _text(canvas, f"fps={_fmt(yolo.get('fps'))} latency={_fmt(yolo.get('latency_ms'))} ms", (rows[2][0] + 24, rows[2][1] + 118), 0.62, c["muted"], 1)
    _text(canvas, f"detections={yolo.get('detections_count', 0)}", (rows[2][0] + 24, rows[2][1] + 158), 0.62, c["muted"], 1)
    if str(yolo.get("mode", "off")).lower() == "off":
        _pill(canvas, (rows[2][0] + 24, rows[2][1] + rows[2][3] - 58, 230, 34), "YOLO OFF - intentional", c["off"], c)


def _page_safety(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = rect
    nodes = _cols((x, y + 80, w, 230), 4, 24)
    data = [
        ("LiDAR / YOLO / TTC", s.get("base_risk", {}).get("status", "UNKNOWN"), s.get("base_risk", {}).get("score", 0), "base source"),
        ("H30 pitch/roll", s.get("h30", {}).get("pose_status", "OFF"), s.get("h30", {}).get("pose_score", 0), "yaw excluded"),
        ("G60 speed context", s.get("g60", {}).get("status", "OFF"), 0, "no-fix excluded"),
        ("FINAL RISK", s.get("final_risk", {}).get("status", "UNKNOWN"), s.get("final_risk", {}).get("score", 0), "alerts off"),
    ]
    for i, item in enumerate(data):
        _flow_node(canvas, nodes[i], item, c)
        if i < 3:
            _arrow(canvas, (nodes[i][0] + nodes[i][2] + 4, nodes[i][1] + 115), (nodes[i + 1][0] - 4, nodes[i + 1][1] + 115), c)
    _card(canvas, (x, y + 350, w, h - 350), "SAFETY FLAGS", c, c["info"])
    _chips(canvas, (x + 28, y + 420, w - 56, 76), ["G60_NO_FIX_NO_RISK", "H30_YAW_DISPLAY_ONLY", "G60_COURSE_DISPLAY_ONLY", "ALERTS_OFF", "NO_STM32_CONTROL"], c)
    _chips(canvas, (x + 28, y + 530, w - 56, 110), s.get("risk_sources", []), c)


def _page_lidar(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = rect
    radar = (x, y, int(w * 0.62), h)
    side = (x + radar[2] + 24, y, w - radar[2] - 24, h)
    _card(canvas, radar, "360 DEGREE LIDAR", c, status_color(s.get("lidar", {}).get("status"), c))
    _draw_radar(canvas, _inset(radar, 32, 70), s, c)
    lidar = s.get("lidar", {})
    _card(canvas, side, "LIDAR STATUS", c, status_color(lidar.get("status"), c))
    _text(canvas, str(lidar.get("status", "OFF")), (side[0] + 28, side[1] + 92), 1.35, status_color(lidar.get("status"), c), 3)
    _text(canvas, f"NEAREST {lidar.get('nearest_mm', 'n/a')} mm", (side[0] + 28, side[1] + 160), 1.0, c["text"], 2)
    for i, key in enumerate(["front_mm", "left_mm", "right_mm", "back_mm"]):
        _text(canvas, f"{key.replace('_mm','').upper():<5} {lidar.get(key, 'n/a')} mm", (side[0] + 34, side[1] + 230 + i * 44), 0.68, c["muted"], 1)
    _text(canvas, f"packets={lidar.get('packets', 0)} points={lidar.get('points', 0)}", (side[0] + 34, side[1] + 440), 0.62, c["muted"], 1)
    _text(canvas, "Indoor close return may be bench/cable/environment.", (side[0] + 34, side[1] + side[3] - 42), 0.54, c["info"], 1)


def _page_pose(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    cols = _cols(rect, 3, 24)
    _card(canvas, cols[0], "H30 ATTITUDE", c, c["info"])
    _draw_attitude(canvas, _inset(cols[0], 30, 70), s, c)
    _card(canvas, cols[1], "YAW COMPASS", c, c["info"])
    _draw_compass(canvas, _inset(cols[1], 36, 78), s, c)
    h30 = s.get("h30", {})
    _card(canvas, cols[2], "H30 QUALITY", c, status_color(h30.get("status"), c))
    for i, line in enumerate([
        f"status: {h30.get('status', 'OFF')}",
        f"valid_rate: {_fmt(h30.get('valid_rate'))}",
        f"accel_norm: {_fmt(h30.get('accel_norm'))}",
        f"quat_norm: {_fmt(h30.get('quat_norm'))}",
        f"pose_status: {h30.get('pose_status', 'OFF')}",
        f"pose_score: {_fmt(h30.get('pose_score'))}",
    ]):
        _text(canvas, line, (cols[2][0] + 28, cols[2][1] + 82 + i * 46), 0.64, c["text"] if i == 0 else c["muted"], 1)
    _chips(canvas, (cols[2][0] + 24, cols[2][1] + cols[2][3] - 116, cols[2][2] - 48, 82), ["YAW DISPLAY ONLY", "ALERT OFF"], c)


def _page_gnss(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = rect
    top = (x, y, w, 150)
    _card(canvas, top, "G60 GNSS STATUS", c, status_color(s.get("g60", {}).get("status"), c))
    g = s.get("g60", {})
    _text(canvas, str(g.get("status", "OFF")), (x + 32, y + 92), 1.2, status_color(g.get("status"), c), 3)
    _text(canvas, f"antenna={g.get('antenna_status','n/a')} sats={g.get('num_satellites','n/a')} in_view={g.get('satellites_in_view','n/a')} hdop={g.get('hdop','n/a')}", (x + 420, y + 94), 0.72, c["text"], 2)
    cols = _cols((x, y + 176, w, h - 176), 2, 24)
    _card(canvas, cols[0], "LOCAL MAP / TRAJECTORY", c, status_color(g.get("status"), c))
    _draw_gnss_map(canvas, _inset(cols[0], 28, 70), s, c)
    _card(canvas, cols[1], "POSITION AND FLAGS", c, c["info"])
    for i, line in enumerate([
        f"lat: {g.get('latitude_deg') if g.get('fix_valid') else 'n/a'}",
        f"lon: {g.get('longitude_deg') if g.get('fix_valid') else 'n/a'}",
        f"speed: {_fmt(g.get('speed_mps')) if g.get('fix_valid') else 'n/a'} m/s",
        f"course: {_fmt(g.get('course_deg')) if g.get('fix_valid') else 'n/a'} DISPLAY ONLY",
    ]):
        _text(canvas, line, (cols[1][0] + 28, cols[1][1] + 84 + i * 48), 0.68, c["muted"], 1)
    _chips(canvas, (cols[1][0] + 24, cols[1][1] + cols[1][3] - 126, cols[1][2] - 48, 90), ["NO_FIX_NO_RISK", "COURSE_DISPLAY_ONLY", "ALERT OFF"], c)


def _page_yolo(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    y = s.get("yolo", {})
    _card(canvas, rect, "YOLO REAL / INT8 / NPU STATUS", c, status_color(_yolo_status(s), c))
    lines = [
        f"mode: {y.get('mode', 'off')}",
        f"device: {y.get('device', 'AUTO')}",
        f"real_available: {y.get('real_available')}",
        f"model: {y.get('model', '')}",
        f"fps: {_fmt(y.get('fps'))}",
        f"latency_ms: {_fmt(y.get('latency_ms'))}",
        f"detections: {y.get('detections_count', 0)}",
        "mAP / precision / recall: NOT VERIFIED",
        "custom model trained: NO",
    ]
    for i, line in enumerate(lines):
        _text(canvas, line, (rect[0] + 40, rect[1] + 90 + i * 48), 0.78 if i < 3 else 0.62, c["text"] if i < 3 else c["muted"], 2 if i < 3 else 1)


def _page_health(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    top = (rect[0], rect[1], rect[2], 250)
    cards = _cols(top, 4, 16)
    statuses = [
        ("Camera Front", _camera_status_one(s, "front_main")),
        ("Camera Left", _camera_status_one(s, "rear_left")),
        ("Camera Right", _camera_status_one(s, "rear_right")),
        ("LiDAR", s.get("lidar", {}).get("status", "OFF")),
    ]
    for card, (name, status) in zip(cards, statuses):
        _card(canvas, card, name.upper(), c, status_color(status, c))
        _text(canvas, str(status), (card[0] + 18, card[1] + 100), 0.72, status_color(status, c), 2)
        if name.startswith("Camera"):
            key = {"Camera Front": "front_main", "Camera Left": "rear_left", "Camera Right": "rear_right"}[name]
            cam = s.get("cameras", {}).get(key, {})
            _text(canvas, f"fps={_fmt(cam.get('fps'))} age={_fmt(cam.get('age_ms'))} ms", (card[0] + 18, card[1] + 148), 0.5, c["muted"], 1)
    mid = (rect[0], rect[1] + 276, rect[2], 210)
    cards2 = _cols(mid, 4, 16)
    statuses2 = [
        ("H30", s.get("h30", {}).get("status", "OFF")),
        ("G60", s.get("g60", {}).get("status", "OFF")),
        ("YOLO", _yolo_status(s)),
        ("Voice USB", s.get("voice", {}).get("status", "UNKNOWN")),
    ]
    for card, (name, status) in zip(cards2, statuses2):
        _card(canvas, card, name.upper(), c, status_color(status, c))
        _text(canvas, str(status), (card[0] + 18, card[1] + 94), 0.64, status_color(status, c), 2)
        if name == "Voice USB":
            _text(canvas, "READ ONLY / NO COMMANDS", (card[0] + 18, card[1] + 142), 0.48, c["muted"], 1)
    lower = (rect[0], rect[1] + 514, rect[2], rect[3] - 514)
    _card(canvas, lower, "KNOWN WARNINGS AND TRUTHFULNESS", c, c["info"])
    lines = [
        "camera fps may be low after replug; monitor in stability tests",
        "VIDIOC_QBUF Bad file descriptor on exit is release-stage WARN if main_flow_ok=True",
        "G60_NO_FIX indoor is INFO/WARN, not FAIL",
        "STM32 alert integration: NOT CONNECTED TO DK2500",
        "Voice protocol: UNKNOWN / READ_ONLY_PROBE_ONLY",
    ]
    for i, line in enumerate(lines):
        _text(canvas, line, (lower[0] + 32, lower[1] + 86 + i * 44), 0.62, c["muted"], 1)


def _page_recording(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    rec = s.get("recording", {})
    _card(canvas, rect, "RECORDING / DATASET STATUS", c, c["record"] if rec.get("enabled") else c["off"])
    path = Path(str(rec.get("path") or "")).name or "none"
    lines = [
        f"mode: {s.get('mode', 'LIVE')}",
        f"recording: {'ON' if rec.get('enabled') else 'OFF'}",
        f"path: {path}",
        f"samples_recorded: {rec.get('samples_recorded', 0)}",
        "pseudo labels are not manual ground truth",
        "demo data is not field validation",
    ]
    for i, line in enumerate(lines):
        _text(canvas, line, (rect[0] + 42, rect[1] + 96 + i * 54), 0.78 if i < 2 else 0.64, c["text"] if i < 2 else c["muted"], 2 if i < 2 else 1)


def _page_demo(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    _card(canvas, rect, "DEMO / SIMULATION TRUTHFULNESS", c, c["demo"])
    lines = [
        f"DEMO_MODE={s.get('demo_mode', False)}",
        f"simulated_data={s.get('truthfulness', {}).get('simulated_data', False)}",
        "not_real_world_validation=True for demo sessions",
        "simulated G60 fix cannot replace outdoor first fix",
        "pseudo labels cannot replace manual annotations",
        "custom model trained = NO",
        "mAP / precision / recall = NOT VERIFIED",
    ]
    for i, line in enumerate(lines):
        _text(canvas, line, (rect[0] + 44, rect[1] + 100 + i * 54), 0.82 if i == 0 else 0.66, c["demo"] if i == 0 else c["text"], 2 if i == 0 else 1)


def _camera_panel(canvas: Any, rect: tuple[int, int, int, int], title: str, s: Dict[str, Any], key: str, c: Dict[str, tuple[int, int, int]], big: bool = False) -> None:
    frames = s.get("_frames", {}) or {}
    frame = frames.get(key)
    _card(canvas, rect, title, c, c["accent"])
    inner = _inset(rect, 18, 60)
    if frame is not None and cv2 is not None:
        try:
            resized = _fit_image(frame, (inner[2], inner[3]))
            ix = inner[0] + (inner[2] - resized.shape[1]) // 2
            iy = inner[1] + (inner[3] - resized.shape[0]) // 2
            canvas[iy:iy + resized.shape[0], ix:ix + resized.shape[1]] = resized
            return
        except Exception:
            pass
    cv2.rectangle(canvas, (inner[0], inner[1]), (inner[0] + inner[2], inner[1] + inner[3]), c["panel_alt"], -1)
    for gx in range(inner[0], inner[0] + inner[2], 48):
        cv2.line(canvas, (gx, inner[1]), (gx, inner[1] + inner[3]), c["grid"], 1)
    for gy in range(inner[1], inner[1] + inner[3], 48):
        cv2.line(canvas, (inner[0], gy), (inner[0] + inner[2], gy), c["grid"], 1)
    _text_center(canvas, "NO VIDEO FRAME" if s.get("mode") != "REPLAY" else "NO VIDEO FRAME IN REPLAY", (inner[0] + inner[2] // 2, inner[1] + inner[3] // 2), 0.9 if big else 0.6, c["muted"], 2)


def _draw_radar(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = rect
    cx, cy = x + w // 2, y + h // 2
    r = max(30, min(w, h) // 2 - 18)
    for frac, label in [(0.25, "0.5m"), (0.5, "1m"), (0.75, "2m"), (1.0, "5m")]:
        rr = int(r * frac)
        cv2.circle(canvas, (cx, cy), rr, c["grid"], 1)
        _text(canvas, label, (cx + rr + 4, cy - 4), 0.42, c["muted"], 1)
    cv2.line(canvas, (cx, cy - r), (cx, cy + r), c["grid"], 1)
    cv2.line(canvas, (cx - r, cy), (cx + r, cy), c["grid"], 1)
    _text(canvas, "FRONT", (cx - 38, cy - r - 12), 0.52, c["text"], 1)
    lidar = s.get("lidar", {})
    sectors = [("front_mm", 0), ("right_mm", 90), ("back_mm", 180), ("left_mm", 270)]
    for key, deg in sectors:
        val = lidar.get(key)
        dist = 5000 if val in (None, "") else max(0, min(5000, float(val)))
        rr = int(r * (dist / 5000.0))
        ang = math.radians(deg - 90)
        px, py = int(cx + math.cos(ang) * rr), int(cy + math.sin(ang) * rr)
        col = c["danger"] if dist < 600 else (c["warn"] if dist < 1200 else c["ok"])
        cv2.circle(canvas, (px, py), 10, col, -1)
    nearest = lidar.get("nearest_mm")
    _text_center(canvas, f"nearest {nearest if nearest is not None else 'n/a'} mm", (cx, cy + r + 26), 0.62, status_color(lidar.get("status"), c), 2)


def _draw_attitude(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = rect
    h30 = s.get("h30", {})
    pitch = _num(h30.get("pitch_deg"), 0.0)
    roll = _num(h30.get("roll_deg"), 0.0)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), c["panel_alt"], -1)
    cx, cy = x + w // 2, y + h // 2
    radius = max(80, min(w, h) // 2 - 30)
    cv2.circle(canvas, (cx, cy), radius, c["border"], 2)
    offset = int(max(-radius * 0.5, min(radius * 0.5, pitch * 3)))
    angle = math.radians(roll)
    length = int(radius * 0.9)
    dx = int(math.cos(angle) * length)
    dy = int(math.sin(angle) * length)
    line_y = cy + offset
    cv2.line(canvas, (cx - dx, line_y - dy), (cx + dx, line_y + dy), c["warn"], 4)
    _text(canvas, f"Pitch {pitch:+.1f} deg", (x + 24, y + 46), 0.72, c["text"], 2)
    _text(canvas, f"Roll  {roll:+.1f} deg", (x + 24, y + 88), 0.72, c["text"], 2)


def _draw_compass(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = rect
    yaw = _num(s.get("h30", {}).get("yaw_deg"), 0.0)
    cx, cy = x + w // 2, y + h // 2
    r = min(w, h) // 2 - 32
    cv2.circle(canvas, (cx, cy), r, c["border"], 2)
    for label, deg in [("N", -90), ("E", 0), ("S", 90), ("W", 180)]:
        ax = int(cx + math.cos(math.radians(deg)) * (r - 20))
        ay = int(cy + math.sin(math.radians(deg)) * (r - 20))
        _text_center(canvas, label, (ax, ay + 6), 0.62, c["text"], 2)
    ang = math.radians(yaw - 90)
    cv2.line(canvas, (cx, cy), (int(cx + math.cos(ang) * (r - 26)), int(cy + math.sin(ang) * (r - 26))), c["info"], 4)
    _text_center(canvas, f"Yaw {yaw:+.1f}", (cx, cy + r + 28), 0.68, c["text"], 2)
    _pill(canvas, (x + 24, y + h - 46, min(w - 48, 210), 32), "DISPLAY ONLY", c["info"], c)


def _draw_gnss_map(canvas: Any, rect: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w, y + h), c["panel_alt"], -1)
    for gx in range(x, x + w, 54):
        cv2.line(canvas, (gx, y), (gx, y + h), c["grid"], 1)
    for gy in range(y, y + h, 54):
        cv2.line(canvas, (x, gy), (x + w, gy), c["grid"], 1)
    g = s.get("g60", {})
    if not g.get("fix_valid"):
        _text_center(canvas, "G60_NO_FIX", (x + w // 2, y + h // 2 - 24), 1.0, c["no_fix"], 3)
        _text_center(canvas, "Waiting for first outdoor fix", (x + w // 2, y + h // 2 + 28), 0.62, c["muted"], 1)
        _text_center(canvas, "NO_FIX_NO_RISK", (x + w // 2, y + h // 2 + 72), 0.6, c["info"], 2)
    else:
        _text_center(canvas, "LOCAL TRACK", (x + w // 2, y + 42), 0.72, c["ok"], 2)
        cv2.circle(canvas, (x + w // 2, y + h // 2), 12, c["ok"], -1)


def _flow_node(canvas: Any, rect: tuple[int, int, int, int], data: tuple[str, Any, Any, str], c: Dict[str, tuple[int, int, int]]) -> None:
    title, status, score, note = data
    _card(canvas, rect, title, c, status_color(status, c))
    _text(canvas, str(status), (rect[0] + 20, rect[1] + 88), 0.82, status_color(status, c), 2)
    _text(canvas, f"score {_fmt(score)}", (rect[0] + 20, rect[1] + 132), 0.62, c["text"], 1)
    _text(canvas, note, (rect[0] + 20, rect[1] + 176), 0.5, c["muted"], 1)


def _card(canvas: Any, rect: tuple[int, int, int, int], title: str, c: Dict[str, tuple[int, int, int]], accent: tuple[int, int, int] | None = None) -> None:
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w, y + h), c["panel"], -1)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), accent or c["border"], 2)
    cv2.rectangle(canvas, (x, y), (x + w, y + 48), c["panel_alt"], -1)
    _text(canvas, title, (x + 18, y + 32), 0.58, c["text"], 2)


def _pill(canvas: Any, rect: tuple[int, int, int, int], text: str, color: tuple[int, int, int], c: Dict[str, tuple[int, int, int]], scale: float = 0.48, thick: int = 1) -> None:
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w, y + h), _blend(color, c["panel"], 0.45), -1)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), color, 2)
    _text_center(canvas, text, (x + w // 2, y + h // 2 + int(8 * scale)), scale, c["text"], thick)


def _chips(canvas: Any, rect: tuple[int, int, int, int], chips: list[Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = rect
    cx, cy = x, y
    for raw in chips[:12]:
        text = str(raw)[:28]
        tw = min(w, 24 + int(len(text) * 10))
        if cx + tw > x + w:
            cx = x
            cy += 34
        if cy + 28 > y + h:
            break
        _pill(canvas, (cx, cy, tw, 28), text, status_color(text, c), c, scale=0.36)
        cx += tw + 10


def _arrow(canvas: Any, p1: tuple[int, int], p2: tuple[int, int], c: Dict[str, tuple[int, int, int]]) -> None:
    cv2.arrowedLine(canvas, p1, p2, c["accent"], 3, tipLength=0.18)


def _text(canvas: Any, text: str, pos: tuple[int, int], scale: float, color: tuple[int, int, int], thick: int = 1) -> None:
    cv2.putText(canvas, str(text), pos, cv2.FONT_HERSHEY_DUPLEX, scale, color, thick, cv2.LINE_AA)


def _text_center(canvas: Any, text: str, pos: tuple[int, int], scale: float, color: tuple[int, int, int], thick: int = 1) -> None:
    (tw, th), _ = cv2.getTextSize(str(text), cv2.FONT_HERSHEY_DUPLEX, scale, thick)
    _text(canvas, str(text), (pos[0] - tw // 2, pos[1] + th // 2), scale, color, thick)


def _cols(rect: tuple[int, int, int, int], n: int, gap: int) -> list[tuple[int, int, int, int]]:
    x, y, w, h = rect
    cw = (w - gap * (n - 1)) // n
    return [(x + i * (cw + gap), y, cw, h) for i in range(n)]


def _rows(rect: tuple[int, int, int, int], n: int, gap: int) -> list[tuple[int, int, int, int]]:
    x, y, w, h = rect
    rh = (h - gap * (n - 1)) // n
    return [(x, y + i * (rh + gap), w, rh) for i in range(n)]


def _inset(rect: tuple[int, int, int, int], pad: int, top_extra: int = 0) -> tuple[int, int, int, int]:
    x, y, w, h = rect
    return (x + pad, y + top_extra, max(10, w - 2 * pad), max(10, h - top_extra - pad))


def _fit_image(frame: Any, size: tuple[int, int]) -> Any:
    tw, th = size
    h, w = frame.shape[:2]
    scale = min(tw / max(1, w), th / max(1, h))
    return cv2.resize(frame, (max(1, int(w * scale)), max(1, int(h * scale))))


def _blend(a: tuple[int, int, int], b: tuple[int, int, int], ratio: float) -> tuple[int, int, int]:
    return tuple(int(a[i] * ratio + b[i] * (1.0 - ratio)) for i in range(3))


def _camera_status(s: Dict[str, Any]) -> str:
    cams = s.get("cameras", {}) or {}
    if not cams:
        return "OFF"
    opened = sum(1 for v in cams.values() if v.get("opened"))
    if opened == len(cams):
        return "OK"
    if opened:
        return "WARNING"
    return "OFF"


def _camera_status_one(s: Dict[str, Any], key: str) -> str:
    cam = (s.get("cameras", {}) or {}).get(key, {})
    if not cam:
        return "OFF"
    if cam.get("opened"):
        fps = _num(cam.get("fps"), 0.0)
        return "WARNING" if 0.0 < fps < 3.0 else "OK"
    return "OFF"


def _yolo_status(s: Dict[str, Any]) -> str:
    y = s.get("yolo", {})
    mode = str(y.get("mode", "off")).lower()
    if mode == "off":
        return "OFF"
    if y.get("error"):
        return "ERROR"
    if y.get("real_available") or mode == "mock":
        return "OK"
    return "WARNING"


def _fmt(value: Any) -> str:
    try:
        if value is None or value == "":
            return "n/a"
        return f"{float(value):.2f}"
    except Exception:
        return str(value)


def _num(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default
