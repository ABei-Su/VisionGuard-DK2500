"""RC10.3 productized OpenCV page renderer.

This renderer is a presentation layer. It consumes RC10 state dictionaries and
does not alter fusion, sensor data, alerts, voice control, or model loading.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict

try:
    import cv2  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore

from .rc10_3_theme import status_color

PAGES = ["overview", "cameras", "safety", "lidar", "pose", "gnss", "yolo", "health", "recording", "demo"]


def render_product_page(canvas: Any, state: Dict[str, Any], page: str, colors: Dict[str, tuple[int, int, int]]) -> None:
    if cv2 is None:
        return
    page = page if page in PAGES else "overview"
    _background(canvas, colors)
    _header(canvas, state, page, colors)
    rect = (34, 118, canvas.shape[1] - 68, canvas.shape[0] - 190)
    {
        "overview": _overview,
        "cameras": _cameras,
        "safety": _safety,
        "lidar": _lidar,
        "pose": _pose,
        "gnss": _gnss,
        "yolo": _yolo,
        "health": _health,
        "recording": _recording,
        "demo": _demo,
    }[page](canvas, rect, state, colors)
    _footer(canvas, colors)


def _background(img: Any, c: Dict[str, tuple[int, int, int]]) -> None:
    img[:] = c["bg"]
    h, w = img.shape[:2]
    for x in range(0, w, 96):
        cv2.line(img, (x, 0), (x, h), c["grid"], 1)
    for y in range(0, h, 96):
        cv2.line(img, (0, y), (w, y), c["grid"], 1)
    cv2.rectangle(img, (0, 0), (w, h), (3, 8, 15), 18)


def _header(img: Any, s: Dict[str, Any], page: str, c: Dict[str, tuple[int, int, int]]) -> None:
    w = img.shape[1]
    cv2.rectangle(img, (0, 0), (w, 96), c["panel"], -1)
    cv2.line(img, (0, 96), (w, 96), c["accent"], 2)
    _txt(img, "VisionGuard RC10.3", (34, 38), 0.94, c["text"], 2)
    _txt(img, "Productization & Web Operations Pack", (36, 70), 0.48, c["muted"], 1)
    _center(img, page.upper(), (w // 2, 50), 1.08, c["text"], 2)
    mode = str(s.get("mode", "LIVE")).upper()
    base = s.get("base_risk", {}).get("status", "UNKNOWN")
    final = s.get("final_risk", {}).get("status", "UNKNOWN")
    _pill(img, (w - 650, 25, 110, 42), mode, c["demo"] if "DEMO" in mode else c["accent"], c)
    _pill(img, (w - 526, 25, 150, 42), f"BASE {base}", status_color(base, c), c)
    _pill(img, (w - 360, 18, 205, 56), f"FINAL {final}", status_color(final, c), c, 0.62, 2)
    _pill(img, (w - 138, 25, 106, 42), "ALERTS OFF", c["off"], c, 0.42)


def _footer(img: Any, c: Dict[str, tuple[int, int, int]]) -> None:
    h, w = img.shape[:2]
    cv2.rectangle(img, (0, h - 54), (w, h), c["panel"], -1)
    nav = "1 Overview  2 Cameras  3 Safety  4 LiDAR  5 Pose  6 GNSS  7 YOLO  8 Health  9 Rec  0 Demo"
    _txt(img, nav, (34, h - 20), 0.48, c["muted"], 1)
    _txt(img, "Tab/n Next | p Back | s Screenshot | e Export All | q Exit", (w - 610, h - 20), 0.48, c["text"], 1)


def _overview(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = r
    risk = (x, y, int(w * 0.34), int(h * 0.52))
    final = s.get("final_risk", {})
    _card(img, risk, "FINAL RISK DECISION", c, status_color(final.get("status"), c), fill=status_color(final.get("status"), c), fill_alpha=0.16)
    _txt(img, str(final.get("status", "UNKNOWN")), (risk[0] + 34, risk[1] + 126), 2.15, status_color(final.get("status"), c), 4)
    _txt(img, f"score {num(final.get('score')):.2f}", (risk[0] + 40, risk[1] + 204), 1.0, c["text"], 2)
    _chips(img, (risk[0] + 30, risk[1] + risk[3] - 110, risk[2] - 60, 84), s.get("risk_sources", []), c)
    grid = (x + risk[2] + 24, y, w - risk[2] - 24, risk[3])
    cards = _grid(grid, 2, 3, 18)
    items = [
        ("LiDAR", s.get("lidar", {}).get("status", "OFF"), f"nearest {s.get('lidar', {}).get('nearest_mm', 'n/a')} mm"),
        ("H30 Pose", s.get("h30", {}).get("status", "OFF"), f"pitch {fmt(s.get('h30', {}).get('pitch_deg'))} roll {fmt(s.get('h30', {}).get('roll_deg'))}"),
        ("G60 GNSS", s.get("g60", {}).get("status", "OFF"), f"antenna {s.get('g60', {}).get('antenna_status', 'n/a')}"),
        ("YOLO", yolo_status(s), f"device {s.get('yolo', {}).get('device', 'AUTO')} det {s.get('yolo', {}).get('detections_count', 0)}"),
        ("Voice USB", s.get("voice", {}).get("status", "UNKNOWN"), "read-only / protocol unknown"),
        ("Recording", "OK" if s.get("recording", {}).get("enabled") else "OFF", Path(str(s.get("recording", {}).get("path") or "none")).name),
    ]
    for card, item in zip(cards, items):
        _metric_card(img, card, *item, c)
    bottom = (x, y + risk[3] + 24, w, h - risk[3] - 24)
    cols = _cols(bottom, 3, 24)
    _card(img, cols[0], "RADAR SNAPSHOT", c, status_color(s.get("lidar", {}).get("status"), c))
    _radar(img, _inside(cols[0], 24, 62), s, c)
    _card(img, cols[1], "ATTITUDE SNAPSHOT", c, c["info"])
    _attitude(img, _inside(cols[1], 28, 66), s, c)
    _card(img, cols[2], "GNSS SNAPSHOT", c, status_color(s.get("g60", {}).get("status"), c))
    _gnss_panel(img, _inside(cols[2], 22, 62), s, c)


def _cameras(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = r
    main = (x, y, int(w * 0.68), h)
    side = (x + main[2] + 22, y, w - main[2] - 22, h)
    _camera_panel(img, main, "FRONT_MAIN", "front_main", s, c, True)
    rows = _rows(side, 3, 18)
    _camera_panel(img, rows[0], "REAR_LEFT", "rear_left", s, c)
    _camera_panel(img, rows[1], "REAR_RIGHT", "rear_right", s, c)
    yolo = s.get("yolo", {})
    _card(img, rows[2], "YOLO PERCEPTION", c, status_color(yolo_status(s), c))
    _txt(img, f"{str(yolo.get('mode','off')).upper()}  device={yolo.get('device','AUTO')}", (rows[2][0] + 24, rows[2][1] + 80), 0.76, c["text"], 2)
    _txt(img, f"fps={fmt(yolo.get('fps'))} latency={fmt(yolo.get('latency_ms'))} ms", (rows[2][0] + 24, rows[2][1] + 126), 0.6, c["muted"], 1)
    _txt(img, f"detections={yolo.get('detections_count', 0)}  accuracy not verified", (rows[2][0] + 24, rows[2][1] + 168), 0.58, c["warn"], 1)


def _safety(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = r
    nodes = _cols((x, y + 90, w, 250), 4, 24)
    data = [
        ("BASE RISK", s.get("base_risk", {}).get("status", "UNKNOWN"), s.get("base_risk", {}).get("score", 0), "LiDAR / YOLO / TTC"),
        ("H30 POSE", s.get("h30", {}).get("pose_status", "OFF"), s.get("h30", {}).get("pose_score", 0), "pitch/roll only"),
        ("G60 CONTEXT", s.get("g60", {}).get("status", "OFF"), 0, "no-fix excluded"),
        ("FINAL", s.get("final_risk", {}).get("status", "UNKNOWN"), s.get("final_risk", {}).get("score", 0), "alerts off"),
    ]
    for i, item in enumerate(data):
        _flow(img, nodes[i], item, c)
        if i < 3:
            cv2.arrowedLine(img, (nodes[i][0] + nodes[i][2] + 4, nodes[i][1] + 125), (nodes[i + 1][0] - 4, nodes[i + 1][1] + 125), c["accent"], 4, tipLength=0.15)
    _card(img, (x, y + 390, w, h - 390), "SAFETY CONSTRAINTS", c, c["info"])
    _chips(img, (x + 32, y + 460, w - 64, 132), ["G60_NO_FIX_NO_RISK", "H30_YAW_DISPLAY_ONLY", "G60_COURSE_DISPLAY_ONLY", "ALERTS_OFF", "NO_STM32_CONTROL"], c)
    _chips(img, (x + 32, y + 608, w - 64, 96), s.get("risk_sources", []), c)


def _lidar(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = r
    left = (x, y, int(w * 0.64), h)
    right = (x + left[2] + 24, y, w - left[2] - 24, h)
    lidar = s.get("lidar", {})
    _card(img, left, "LIDAR RADAR OPERATOR VIEW", c, status_color(lidar.get("status"), c))
    _radar(img, _inside(left, 34, 74), s, c)
    _card(img, right, "SECTOR SUMMARY", c, status_color(lidar.get("status"), c))
    _txt(img, str(lidar.get("status", "OFF")), (right[0] + 28, right[1] + 92), 1.45, status_color(lidar.get("status"), c), 3)
    _txt(img, f"NEAREST {lidar.get('nearest_mm', 'n/a')} mm", (right[0] + 28, right[1] + 160), 1.1, c["text"], 2)
    for i, key in enumerate(["front_mm", "left_mm", "right_mm", "back_mm"]):
        _txt(img, f"{key[:-3].upper():>5}: {lidar.get(key, 'n/a')} mm", (right[0] + 34, right[1] + 238 + i * 46), 0.68, c["muted"], 1)
    _txt(img, "thresholds: warn <1200mm | danger <600mm", (right[0] + 34, right[1] + 460), 0.58, c["warn"], 1)
    _txt(img, f"packets={lidar.get('packets', 0)} points={lidar.get('points', 0)} age={fmt(lidar.get('age_ms'))}ms", (right[0] + 34, right[1] + 510), 0.56, c["muted"], 1)
    _txt(img, "Indoor close returns can be bench/cable/environment.", (right[0] + 34, right[1] + right[3] - 38), 0.52, c["info"], 1)


def _pose(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    cols = _cols(r, 3, 24)
    h30 = s.get("h30", {})
    _card(img, cols[0], "H30 ATTITUDE HORIZON", c, c["info"])
    _attitude(img, _inside(cols[0], 30, 72), s, c)
    _card(img, cols[1], "YAW COMPASS", c, c["info"])
    _compass(img, _inside(cols[1], 32, 76), s, c)
    _card(img, cols[2], "QUALITY & POSE RISK", c, status_color(h30.get("status"), c))
    lines = [
        f"status {h30.get('status','OFF')}",
        f"valid_rate {fmt(h30.get('valid_rate'))}",
        f"accel_norm {fmt(h30.get('accel_norm'))}",
        f"quat_norm {fmt(h30.get('quat_norm'))}",
        f"pose_status {h30.get('pose_status','OFF')}",
        f"pose_score {fmt(h30.get('pose_score'))}",
        "yaw DISPLAY ONLY",
    ]
    for i, line in enumerate(lines):
        _txt(img, line, (cols[2][0] + 28, cols[2][1] + 88 + i * 46), 0.64, c["text"] if i == 0 else c["muted"], 1)
    _chips(img, (cols[2][0] + 24, cols[2][1] + cols[2][3] - 98, cols[2][2] - 48, 72), ["YAW DISPLAY ONLY", "ALERT OFF"], c)


def _gnss(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = r
    g = s.get("g60", {})
    _card(img, (x, y, w, 150), "G60 GNSS STATUS", c, status_color(g.get("status"), c))
    _txt(img, str(g.get("status", "OFF")), (x + 34, y + 96), 1.18, status_color(g.get("status"), c), 3)
    _txt(img, f"antenna={g.get('antenna_status','n/a')} sats={g.get('num_satellites','n/a')} in_view={g.get('satellites_in_view','n/a')} hdop={g.get('hdop','n/a')}", (x + 460, y + 96), 0.68, c["text"], 2)
    cols = _cols((x, y + 176, w, h - 176), 2, 24)
    _card(img, cols[0], "LOCAL GRID / WAITING PANEL", c, status_color(g.get("status"), c))
    _gnss_panel(img, _inside(cols[0], 28, 72), s, c)
    _card(img, cols[1], "POSITION AND SAFETY", c, c["info"])
    rows = [
        f"lat {g.get('latitude_deg') if g.get('fix_valid') else 'n/a'}",
        f"lon {g.get('longitude_deg') if g.get('fix_valid') else 'n/a'}",
        f"speed {fmt(g.get('speed_mps')) if g.get('fix_valid') else 'n/a'} m/s",
        f"course {fmt(g.get('course_deg')) if g.get('fix_valid') else 'n/a'} DISPLAY ONLY",
    ]
    for i, line in enumerate(rows):
        _txt(img, line, (cols[1][0] + 32, cols[1][1] + 92 + i * 54), 0.68, c["muted"], 1)
    _chips(img, (cols[1][0] + 28, cols[1][1] + cols[1][3] - 120, cols[1][2] - 56, 86), ["NO_FIX_NO_RISK", "COURSE_DISPLAY_ONLY", "WAITING FOR OPEN SKY"], c)


def _yolo(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    y = s.get("yolo", {})
    _card(img, r, "YOLO PERCEPTION PIPELINE", c, status_color(yolo_status(s), c))
    left = (r[0] + 40, r[1] + 92)
    _txt(img, f"MODE {str(y.get('mode','off')).upper()}    DEVICE {y.get('device','AUTO')}", left, 1.0, c["text"], 2)
    _txt(img, f"FPS {fmt(y.get('fps'))}    LATENCY {fmt(y.get('latency_ms'))} ms    DETECTIONS {y.get('detections_count', 0)}", (left[0], left[1] + 78), 0.82, c["accent"], 2)
    _txt(img, f"model {y.get('model','n/a')}", (left[0], left[1] + 142), 0.62, c["muted"], 1)
    _chips(img, (left[0], left[1] + 220, r[2] - 80, 100), ["Accuracy not verified", "custom_model_trained=NO", "mAP/precision/recall=NOT VERIFIED"], c)


def _health(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    items = [
        ("Camera Front", cam_status(s, "front_main"), camera_note(s, "front_main")),
        ("Camera Left", cam_status(s, "rear_left"), camera_note(s, "rear_left")),
        ("Camera Right", cam_status(s, "rear_right"), camera_note(s, "rear_right")),
        ("LiDAR", s.get("lidar", {}).get("status", "OFF"), f"packets {s.get('lidar', {}).get('packets', 0)}"),
        ("H30", s.get("h30", {}).get("status", "OFF"), f"valid {fmt(s.get('h30', {}).get('valid_rate'))}"),
        ("G60", s.get("g60", {}).get("status", "OFF"), "indoor no-fix is not fail"),
        ("YOLO", yolo_status(s), f"device {s.get('yolo', {}).get('device','AUTO')}"),
        ("Voice USB", s.get("voice", {}).get("status", "UNKNOWN"), "read-only / protocol unknown"),
    ]
    cards = _grid(r, 2, 4, 18)
    for card, item in zip(cards, items):
        _metric_card(img, card, *item, c)


def _recording(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    rec = s.get("recording", {})
    _card(img, r, "RECORDING / REPLAY OPERATIONS", c, c["record"] if rec.get("enabled") else c["off"])
    lines = [
        f"mode: {s.get('mode','LIVE')}",
        f"recording: {'ON' if rec.get('enabled') else 'OFF'}",
        f"path: {Path(str(rec.get('path') or '')).name or 'none'}",
        f"samples_recorded: {rec.get('samples_recorded', 0)}",
        "replay/demo never opens control interfaces",
        "pseudo labels are not manual ground truth",
    ]
    for i, line in enumerate(lines):
        _txt(img, line, (r[0] + 42, r[1] + 100 + i * 58), 0.78 if i < 2 else 0.64, c["text"] if i < 2 else c["muted"], 2 if i < 2 else 1)


def _demo(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    _card(img, r, "DEMO / READINESS / TRUTHFULNESS", c, c["demo"], fill=c["demo"], fill_alpha=0.08)
    flags = [
        f"DEMO_MODE={s.get('demo_mode', False)}",
        f"simulated_data={s.get('truthfulness', {}).get('simulated_data', False)}",
        "not_real_world_validation=True for demo sessions",
        "outdoor G60 first fix = NOT VERIFIED",
        "outdoor LiDAR = NOT VERIFIED",
        "manual_ground_truth = NO",
        "custom_model_trained = NO",
        "mAP / precision / recall = NOT VERIFIED",
        "voice protocol = UNKNOWN / READ ONLY",
    ]
    for i, line in enumerate(flags):
        _txt(img, line, (r[0] + 44, r[1] + 98 + i * 48), 0.74 if i == 0 else 0.62, c["demo"] if i == 0 else c["text"], 2 if i == 0 else 1)


def _camera_panel(img: Any, r: tuple[int, int, int, int], title: str, key: str, s: Dict[str, Any], c: Dict[str, tuple[int, int, int]], big: bool = False) -> None:
    _card(img, r, title, c, c["accent"])
    inner = _inside(r, 18, 64)
    frame = (s.get("_frames", {}) or {}).get(key)
    if frame is not None and cv2 is not None:
        try:
            resized = _fit(frame, (inner[2], inner[3]))
            ix = inner[0] + (inner[2] - resized.shape[1]) // 2
            iy = inner[1] + (inner[3] - resized.shape[0]) // 2
            img[iy:iy + resized.shape[0], ix:ix + resized.shape[1]] = resized
        except Exception:
            frame = None
    if frame is None:
        cv2.rectangle(img, (inner[0], inner[1]), (inner[0] + inner[2], inner[1] + inner[3]), c["panel_alt"], -1)
        for gx in range(inner[0], inner[0] + inner[2], 64):
            cv2.line(img, (gx, inner[1]), (gx, inner[1] + inner[3]), c["grid"], 1)
        for gy in range(inner[1], inner[1] + inner[3], 64):
            cv2.line(img, (inner[0], gy), (inner[0] + inner[2], gy), c["grid"], 1)
        _center(img, "NO LIVE FRAME", (inner[0] + inner[2] // 2, inner[1] + inner[3] // 2 - 12), 0.9 if big else 0.62, c["muted"], 2)
        _center(img, "REPLAY / HEADLESS METADATA ONLY", (inner[0] + inner[2] // 2, inner[1] + inner[3] // 2 + 34), 0.52, c["info"], 1)
    cam = (s.get("cameras", {}) or {}).get(key, {})
    _pill(img, (r[0] + 22, r[1] + r[3] - 48, min(430, r[2] - 44), 34), f"fps {fmt(cam.get('fps'))}  age {fmt(cam.get('age_ms'))} ms  {cam.get('actual_width','')}x{cam.get('actual_height','')}", c["glass"], c, 0.42)


def _metric_card(img: Any, r: tuple[int, int, int, int], title: str, status: object, note: str, c: Dict[str, tuple[int, int, int]]) -> None:
    col = status_color(status, c)
    _card(img, r, title, c, col)
    _txt(img, str(status), (r[0] + 22, r[1] + 92), 0.82, col, 2)
    _txt(img, str(note)[:44], (r[0] + 22, r[1] + 142), 0.5, c["muted"], 1)


def _radar(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = r
    cx, cy = x + w // 2, y + h // 2
    radius = min(w, h) // 2 - 24
    for frac, label in [(0.25, "0.5m"), (0.5, "1m"), (0.75, "2m"), (1.0, "5m")]:
        rr = int(radius * frac)
        cv2.circle(img, (cx, cy), rr, c["grid"], 1)
        _txt(img, label, (cx + rr + 5, cy - 5), 0.4, c["muted"], 1)
    for deg, label in [(270, "FRONT"), (0, "RIGHT"), (90, "BACK"), (180, "LEFT")]:
        ax = int(cx + math.cos(math.radians(deg)) * radius)
        ay = int(cy + math.sin(math.radians(deg)) * radius)
        _center(img, label, (ax, ay), 0.48, c["text"], 1)
    lidar = s.get("lidar", {})
    for key, deg in [("front_mm", -90), ("right_mm", 0), ("back_mm", 90), ("left_mm", 180)]:
        val = safe_float(lidar.get(key), 5000.0)
        val = max(0.0, min(5000.0, val))
        rr = int(radius * val / 5000.0)
        px = int(cx + math.cos(math.radians(deg)) * rr)
        py = int(cy + math.sin(math.radians(deg)) * rr)
        col = c["danger"] if val < 600 else c["warn"] if val < 1200 else c["ok"]
        cv2.circle(img, (px, py), 13, col, -1)
    _center(img, f"nearest {lidar.get('nearest_mm', 'n/a')} mm", (cx, cy + radius + 34), 0.64, status_color(lidar.get("status"), c), 2)


def _attitude(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = r
    h30 = s.get("h30", {})
    pitch = safe_float(h30.get("pitch_deg"), 0.0)
    roll = safe_float(h30.get("roll_deg"), 0.0)
    cv2.rectangle(img, (x, y), (x + w, y + h), c["panel_alt"], -1)
    cx, cy = x + w // 2, y + h // 2
    rad = min(w, h) // 2 - 34
    cv2.circle(img, (cx, cy), rad, c["border"], 2)
    offset = int(max(-rad * 0.55, min(rad * 0.55, pitch * 3)))
    ang = math.radians(roll)
    length = int(rad * 0.9)
    dx, dy = int(math.cos(ang) * length), int(math.sin(ang) * length)
    cv2.line(img, (cx - dx, cy + offset - dy), (cx + dx, cy + offset + dy), c["warn"], 5)
    _txt(img, f"Pitch {pitch:+.1f}", (x + 24, y + 52), 0.78, c["text"], 2)
    _txt(img, f"Roll {roll:+.1f}", (x + 24, y + 98), 0.78, c["text"], 2)


def _compass(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = r
    yaw = safe_float(s.get("h30", {}).get("yaw_deg"), 0.0)
    cx, cy = x + w // 2, y + h // 2
    rad = min(w, h) // 2 - 36
    cv2.circle(img, (cx, cy), rad, c["border"], 2)
    for label, deg in [("N", -90), ("E", 0), ("S", 90), ("W", 180)]:
        _center(img, label, (int(cx + math.cos(math.radians(deg)) * (rad - 22)), int(cy + math.sin(math.radians(deg)) * (rad - 22))), 0.62, c["text"], 2)
    ang = math.radians(yaw - 90)
    cv2.line(img, (cx, cy), (int(cx + math.cos(ang) * (rad - 28)), int(cy + math.sin(ang) * (rad - 28))), c["info"], 5)
    _center(img, f"Yaw {yaw:+.1f}", (cx, cy + rad + 34), 0.66, c["text"], 2)
    _pill(img, (x + 24, y + h - 48, min(230, w - 48), 34), "DISPLAY ONLY", c["info"], c, 0.42)


def _gnss_panel(img: Any, r: tuple[int, int, int, int], s: Dict[str, Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w, y + h), c["panel_alt"], -1)
    for gx in range(x, x + w, 58):
        cv2.line(img, (gx, y), (gx, y + h), c["grid"], 1)
    for gy in range(y, y + h, 58):
        cv2.line(img, (x, gy), (x + w, gy), c["grid"], 1)
    g = s.get("g60", {})
    if not g.get("fix_valid"):
        _center(img, "NO FIX", (x + w // 2, y + h // 2 - 54), 1.18, c["no_fix"], 3)
        _center(img, "WAITING FOR OPEN SKY", (x + w // 2, y + h // 2), 0.72, c["text"], 2)
        _center(img, f"antenna {g.get('antenna_status', 'n/a')} | no risk contribution", (x + w // 2, y + h // 2 + 50), 0.54, c["info"], 1)
    else:
        _center(img, "LOCAL TRACK DEMO/REAL FIX", (x + w // 2, y + 48), 0.66, c["ok"], 2)
        cv2.circle(img, (x + w // 2, y + h // 2), 14, c["ok"], -1)


def _flow(img: Any, r: tuple[int, int, int, int], data: tuple[str, Any, Any, str], c: Dict[str, tuple[int, int, int]]) -> None:
    title, status, score, note = data
    _card(img, r, title, c, status_color(status, c))
    _txt(img, str(status), (r[0] + 22, r[1] + 96), 0.82, status_color(status, c), 2)
    _txt(img, f"score {num(score):.2f}", (r[0] + 22, r[1] + 146), 0.62, c["text"], 1)
    _txt(img, str(note), (r[0] + 22, r[1] + 198), 0.5, c["muted"], 1)


def _card(img: Any, r: tuple[int, int, int, int], title: str, c: Dict[str, tuple[int, int, int]], accent: tuple[int, int, int] | None = None, fill: tuple[int, int, int] | None = None, fill_alpha: float = 0.0) -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w, y + h), c["panel"], -1)
    if fill is not None and fill_alpha > 0:
        overlay = img.copy()
        cv2.rectangle(overlay, (x, y), (x + w, y + h), fill, -1)
        cv2.addWeighted(overlay, fill_alpha, img, 1.0 - fill_alpha, 0, img)
    cv2.rectangle(img, (x, y), (x + w, y + h), accent or c["border"], 2)
    cv2.rectangle(img, (x, y), (x + w, y + 52), c["panel_alt"], -1)
    _txt(img, title, (x + 18, y + 35), 0.58, c["text"], 2)


def _pill(img: Any, r: tuple[int, int, int, int], text: str, color: tuple[int, int, int], c: Dict[str, tuple[int, int, int]], scale: float = 0.48, thick: int = 1) -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w, y + h), c["panel_alt"], -1)
    cv2.rectangle(img, (x, y), (x + w, y + h), color, 2)
    _center(img, text, (x + w // 2, y + h // 2 + int(7 * scale)), scale, c["text"], thick)


def _chips(img: Any, r: tuple[int, int, int, int], chips: list[Any], c: Dict[str, tuple[int, int, int]]) -> None:
    x, y, w, h = r
    cx, cy = x, y
    for raw in chips[:14]:
        text = str(raw)[:32]
        tw = min(w, 28 + len(text) * 10)
        if cx + tw > x + w:
            cx = x
            cy += 36
        if cy + 30 > y + h:
            break
        _pill(img, (cx, cy, tw, 30), text, status_color(text, c), c, 0.36)
        cx += tw + 10


def _grid(r: tuple[int, int, int, int], rows: int, cols: int, gap: int) -> list[tuple[int, int, int, int]]:
    x, y, w, h = r
    cw = (w - gap * (cols - 1)) // cols
    ch = (h - gap * (rows - 1)) // rows
    return [(x + col * (cw + gap), y + row * (ch + gap), cw, ch) for row in range(rows) for col in range(cols)]


def _cols(r: tuple[int, int, int, int], n: int, gap: int) -> list[tuple[int, int, int, int]]:
    x, y, w, h = r
    cw = (w - gap * (n - 1)) // n
    return [(x + i * (cw + gap), y, cw, h) for i in range(n)]


def _rows(r: tuple[int, int, int, int], n: int, gap: int) -> list[tuple[int, int, int, int]]:
    x, y, w, h = r
    rh = (h - gap * (n - 1)) // n
    return [(x, y + i * (rh + gap), w, rh) for i in range(n)]


def _inside(r: tuple[int, int, int, int], pad: int, top: int) -> tuple[int, int, int, int]:
    x, y, w, h = r
    return (x + pad, y + top, max(10, w - 2 * pad), max(10, h - top - pad))


def _txt(img: Any, text: str, pos: tuple[int, int], scale: float, color: tuple[int, int, int], thick: int = 1) -> None:
    cv2.putText(img, str(text), pos, cv2.FONT_HERSHEY_DUPLEX, scale, color, thick, cv2.LINE_AA)


def _center(img: Any, text: str, pos: tuple[int, int], scale: float, color: tuple[int, int, int], thick: int = 1) -> None:
    (tw, th), _ = cv2.getTextSize(str(text), cv2.FONT_HERSHEY_DUPLEX, scale, thick)
    _txt(img, text, (pos[0] - tw // 2, pos[1] + th // 2), scale, color, thick)


def _fit(frame: Any, size: tuple[int, int]) -> Any:
    tw, th = size
    h, w = frame.shape[:2]
    scale = min(tw / max(1, w), th / max(1, h))
    return cv2.resize(frame, (max(1, int(w * scale)), max(1, int(h * scale))))


def yolo_status(s: Dict[str, Any]) -> str:
    y = s.get("yolo", {})
    if str(y.get("mode", "off")).lower() == "off":
        return "OFF"
    if y.get("error"):
        return "ERROR"
    return "OK" if y.get("real_available") or str(y.get("mode")).lower() == "mock" else "WARNING"


def cam_status(s: Dict[str, Any], key: str) -> str:
    cam = (s.get("cameras", {}) or {}).get(key, {})
    if not cam:
        return "OFF"
    if cam.get("opened"):
        fps = safe_float(cam.get("fps"), 0.0)
        return "WARNING" if 0 < fps < 3 else "OK"
    return "OFF"


def camera_note(s: Dict[str, Any], key: str) -> str:
    cam = (s.get("cameras", {}) or {}).get(key, {})
    return f"fps {fmt(cam.get('fps'))} age {fmt(cam.get('age_ms'))}ms"


def fmt(value: Any) -> str:
    try:
        if value is None or value == "":
            return "n/a"
        return f"{float(value):.2f}"
    except Exception:
        return str(value)


def num(value: Any) -> float:
    return safe_float(value, 0.0)


def safe_float(value: Any, default: float) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default
