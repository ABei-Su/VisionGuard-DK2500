"""RC11 modern blue-black OpenCV product pages.

Presentation layer only. No sensor parsing, fusion, risk, alert, STM32, model,
or voice-control behavior is changed here.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

try:
    import cv2  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore

from .rc11_theme import status_color

Rect = Tuple[int, int, int, int]
PAGES = ["overview", "cameras", "safety", "lidar", "pose", "gnss", "yolo", "health", "recording", "readiness", "voice", "demo"]


def render_product_page(canvas: Any, state: Dict[str, Any], page: str, colors: Dict[str, Tuple[int, int, int]]) -> None:
    if cv2 is None:
        return
    page = page if page in PAGES else "overview"
    _background(canvas, colors)
    _header(canvas, state, page, colors)
    body = (42, 122, canvas.shape[1] - 84, canvas.shape[0] - 194)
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
        "readiness": _page_readiness,
        "voice": _page_voice,
        "demo": _page_demo,
    }[page](canvas, body, state, colors)
    _footer(canvas, colors)


def _background(img: Any, c: Dict[str, Tuple[int, int, int]]) -> None:
    img[:] = c["bg"]
    h, w = img.shape[:2]
    for y in range(h):
        t = y / max(1, h - 1)
        base = tuple(int(c["bg"][i] * (1 - t) + c["bg2"][i] * t) for i in range(3))
        img[y, :] = base
    for x in range(0, w, 120):
        cv2.line(img, (x, 0), (x, h), c["grid"], 1)
    for y in range(0, h, 120):
        cv2.line(img, (0, y), (w, y), c["grid"], 1)
    cv2.circle(img, (w - 170, 120), 420, (28, 68, 112), 2, cv2.LINE_AA)
    cv2.circle(img, (140, h - 120), 330, (13, 53, 90), 1, cv2.LINE_AA)


def _header(img: Any, s: Dict[str, Any], page: str, c: Dict[str, Tuple[int, int, int]]) -> None:
    w = img.shape[1]
    _glass(img, (24, 20, w - 48, 82), c)
    _text(img, "VisionGuard RC11", (48, 54), 1.05, c["text"], 2)
    _text(img, "Final Consolidation Pack", (50, 84), 0.48, c["secondary"], 1)
    _center(img, page.upper(), (w // 2, 66), 1.18, c["cyan"], 2)
    mode = str(s.get("mode", "LIVE")).upper()
    base = (s.get("base_risk") or {}).get("status", "UNKNOWN")
    final = (s.get("final_risk") or {}).get("status", "UNKNOWN")
    _pill(img, (w - 610, 42, 100, 34), mode, c["demo"] if "DEMO" in mode else c["blue"], c)
    _pill(img, (w - 500, 42, 136, 34), f"BASE {base}", status_color(base, c), c)
    _pill(img, (w - 352, 34, 182, 50), f"FINAL {final}", status_color(final, c), c, scale=0.56, thick=2)
    _pill(img, (w - 156, 42, 116, 34), "ALERTS OFF", c["off"], c, scale=0.42)


def _footer(img: Any, c: Dict[str, Tuple[int, int, int]]) -> None:
    h, w = img.shape[:2]
    cv2.rectangle(img, (0, h - 56), (w, h), c["black"], -1)
    cv2.line(img, (0, h - 56), (w, h - 56), c["border"], 1)
    _text(img, "1 Overview  2 Cameras  3 Safety  4 LiDAR  5 Pose  6 GNSS  7 YOLO  8 Health  9 Rec  R Ready  V Voice  0 Demo", (42, h - 20), 0.48, c["secondary"], 1)
    _text(img, "Tab/n Next | p Back | s Screenshot | e Export All | q Exit", (w - 595, h - 20), 0.48, c["text"], 1)


def _page_overview(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    final = s.get("final_risk") or {}
    base = s.get("base_risk") or {}
    final_rect = (x, y, int(w * 0.39), int(h * 0.68))
    _card(img, final_rect, "FINAL RISK", c, border=status_color(final.get("status"), c), glow=True)
    _text(img, str(final.get("status", "UNKNOWN")), (x + 40, y + 180), 2.75, status_color(final.get("status"), c), 5)
    _text(img, f"{num(final.get('score')):.2f}", (x + 48, y + 300), 1.85, c["text"], 3)
    _text(img, "FINAL SCORE", (x + 55, y + 350), 0.76, c["secondary"], 2)
    _chips(img, (x + 34, y + final_rect[3] - 115, final_rect[2] - 68, 84), s.get("risk_sources") or ["BASE_DANGER", "ALERTS_OFF"], c)

    base_rect = (x, y + final_rect[3] + 24, final_rect[2], h - final_rect[3] - 24)
    _metric_big(img, base_rect, "BASE RISK", str(base.get("status", "UNKNOWN")), f"score {num(base.get('score')):.2f}", status_color(base.get("status"), c), c)

    right_x = x + final_rect[2] + 24
    right_w = w - final_rect[2] - 24
    cards = _grid((right_x, y, right_w, int(h * 0.58)), 2, 3, 22)
    metrics = [
        ("LiDAR", _lidar(s).get("status", "OFF"), f"{_lidar(s).get('nearest_mm', 'n/a')} mm nearest"),
        ("H30 Pose", _h30(s).get("status", "OFF"), f"pitch {fmt(_h30(s).get('pitch_deg'))} / roll {fmt(_h30(s).get('roll_deg'))}"),
        ("G60 GNSS", _g60(s).get("status", "G60_NO_FIX"), "no-fix no risk"),
        ("YOLO", yolo_status(s), f"{_yolo(s).get('device', 'AUTO')} / det {_yolo(s).get('detections_count', 0)}"),
        ("Voice USB", _voice(s).get("status", "USB_PRESENT_PROTOCOL_UNKNOWN"), "read-only / no commands"),
        ("Health", "OK", "systems monitored"),
    ]
    for rect, item in zip(cards, metrics):
        _metric_tile(img, rect, item[0], item[1], item[2], c)
    lower = _cols((right_x, y + int(h * 0.58) + 24, right_w, h - int(h * 0.58) - 24), 3, 22)
    _mini_panel(img, lower[0], "LIDAR", c)
    _draw_radar(img, _inner(lower[0], 24, 62), s, c)
    _mini_panel(img, lower[1], "POSE", c)
    _draw_attitude(img, _inner(lower[1], 26, 62), s, c)
    _mini_panel(img, lower[2], "GNSS", c)
    _draw_gnss_wait(img, _inner(lower[2], 24, 62), s, c)


def _page_cameras(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    main = (x, y, int(w * 0.70), h)
    side = (x + main[2] + 24, y, w - main[2] - 24, h)
    _camera(img, main, "FRONT_MAIN", "front_main", s, c, big=True)
    rows = _rows(side, 3, 20)
    _camera(img, rows[0], "REAR_LEFT", "rear_left", s, c)
    _camera(img, rows[1], "REAR_RIGHT", "rear_right", s, c)
    yolo = _yolo(s)
    _card(img, rows[2], "YOLO STATUS", c, border=status_color(yolo_status(s), c))
    _text(img, f"{str(yolo.get('mode', 'off')).upper()} / {yolo.get('device', 'AUTO')}", (rows[2][0] + 28, rows[2][1] + 78), 0.82, c["text"], 2)
    _text(img, f"fps {fmt(yolo.get('fps'))}   latency {fmt(yolo.get('latency_ms'))} ms", (rows[2][0] + 28, rows[2][1] + 124), 0.58, c["secondary"], 1)
    _text(img, f"detections {yolo.get('detections_count', 0)}", (rows[2][0] + 28, rows[2][1] + 166), 0.68, c["cyan"], 2)
    _text(img, "Accuracy not verified", (rows[2][0] + 28, rows[2][1] + 210), 0.54, c["warn"], 1)


def _page_safety(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    _text(img, "Safety decision chain", (x + 10, y + 42), 0.9, c["text"], 2)
    nodes = _cols((x, y + 100, w, 250), 5, 18)
    labels = [
        ("Sensors", "LiDAR / Cameras"),
        ("Perception", f"YOLO {yolo_status(s)}"),
        ("Context", "H30/G60 display context"),
        ("Fusion", "rules unchanged"),
        ("Final Risk", (s.get("final_risk") or {}).get("status", "UNKNOWN")),
    ]
    for i, (title, value) in enumerate(labels):
        color = status_color(value, c) if i == 4 else c["cyan"]
        _flow_node(img, nodes[i], title, str(value), color, c)
        if i < len(nodes) - 1:
            ymid = nodes[i][1] + nodes[i][3] // 2
            cv2.arrowedLine(img, (nodes[i][0] + nodes[i][2] + 6, ymid), (nodes[i + 1][0] - 6, ymid), c["accent"], 3, tipLength=0.18)
    _card(img, (x, y + 400, w, h - 400), "GUARDRAILS", c, border=c["cyan"])
    _chips(img, (x + 34, y + 475, w - 68, 130), ["G60_NO_FIX_NO_RISK", "H30_YAW_DISPLAY_ONLY", "G60_COURSE_DISPLAY_ONLY", "ALERTS_OFF", "NO_STM32_CONTROL"], c)
    _chips(img, (x + 34, y + 620, w - 68, 90), s.get("risk_sources") or ["BASE_DANGER"], c)


def _page_lidar(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    left = (x, y, int(w * 0.64), h)
    right = (x + left[2] + 24, y, w - left[2] - 24, h)
    lidar = _lidar(s)
    _card(img, left, "LiDAR Radar Panel", c, border=status_color(lidar.get("status"), c), glow=True)
    _draw_radar(img, _inner(left, 35, 72), s, c)
    _card(img, right, "Sector Summary", c, border=status_color(lidar.get("status"), c))
    _text(img, str(lidar.get("status", "OFF")), (right[0] + 30, right[1] + 95), 1.35, status_color(lidar.get("status"), c), 3)
    _text(img, f"NEAREST {lidar.get('nearest_mm', 'n/a')} mm", (right[0] + 30, right[1] + 162), 1.05, c["text"], 2)
    for i, key in enumerate(["front_mm", "left_mm", "right_mm", "back_mm"]):
        _text(img, f"{key.replace('_mm','').upper():>5}: {lidar.get(key, 'n/a')} mm", (right[0] + 34, right[1] + 245 + i * 48), 0.66, c["secondary"], 1)
    _text(img, "risk thresholds: warn <1200mm | danger <600mm", (right[0] + 34, right[1] + 480), 0.56, c["warn"], 1)
    _text(img, f"packets {lidar.get('packets', 0)}  points {lidar.get('points', 0)}  age {fmt(lidar.get('age_ms'))} ms", (right[0] + 34, right[1] + 532), 0.54, c["secondary"], 1)


def _page_pose(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    cols = _cols(r, 3, 24)
    h30 = _h30(s)
    _card(img, cols[0], "Attitude Horizon", c, border=c["cyan"], glow=True)
    _draw_attitude(img, _inner(cols[0], 30, 72), s, c)
    _card(img, cols[1], "Yaw Compass", c, border=c["blue"])
    _draw_compass(img, _inner(cols[1], 30, 72), s, c)
    _card(img, cols[2], "H30 Quality", c, border=status_color(h30.get("status"), c))
    values = [
        ("status", h30.get("status", "OFF")),
        ("valid_rate", fmt(h30.get("valid_rate"))),
        ("accel_norm", fmt(h30.get("accel_norm"))),
        ("quat_norm", fmt(h30.get("quat_norm"))),
        ("pitch", fmt(h30.get("pitch_deg"))),
        ("roll", fmt(h30.get("roll_deg"))),
        ("yaw", f"{fmt(h30.get('yaw_deg'))} DISPLAY ONLY"),
    ]
    for i, (k, v) in enumerate(values):
        _text(img, k.upper(), (cols[2][0] + 30, cols[2][1] + 92 + i * 50), 0.46, c["muted"], 1)
        _text(img, str(v), (cols[2][0] + 190, cols[2][1] + 92 + i * 50), 0.66, c["text"], 1)


def _page_gnss(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    g60 = _g60(s)
    top = (r[0], r[1], r[2], 150)
    _card(img, top, "G60 GNSS", c, border=status_color(g60.get("status"), c), glow=True)
    _text(img, str(g60.get("status", "G60_NO_FIX")), (top[0] + 36, top[1] + 98), 1.25, status_color(g60.get("status"), c), 3)
    _text(img, "WAITING FOR OPEN SKY" if not g60.get("fix_valid") else "FIX ACTIVE", (top[0] + 510, top[1] + 98), 0.82, c["cyan"], 2)
    cols = _cols((r[0], r[1] + 178, r[2], r[3] - 178), 2, 24)
    _card(img, cols[0], "Local Grid Placeholder", c, border=c["blue"])
    _draw_gnss_wait(img, _inner(cols[0], 30, 72), s, c)
    _card(img, cols[1], "Position / Safety", c, border=c["cyan"])
    rows = [
        ("antenna", g60.get("antenna_status", "OK")),
        ("satellites", f"{g60.get('num_satellites', 0)} / in view {g60.get('satellites_in_view', 0)}"),
        ("hdop", g60.get("hdop", "25.5")),
        ("lat/lon", "n/a until fix"),
        ("course", "DISPLAY ONLY"),
        ("risk", "NO_FIX_NO_RISK"),
    ]
    for i, (k, v) in enumerate(rows):
        _text(img, k.upper(), (cols[1][0] + 32, cols[1][1] + 92 + i * 58), 0.48, c["muted"], 1)
        _text(img, str(v), (cols[1][0] + 210, cols[1][1] + 92 + i * 58), 0.70, c["text"], 1)


def _page_yolo(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    y = _yolo(s)
    _card(img, r, "YOLO / OpenVINO Runtime", c, border=status_color(yolo_status(s), c), glow=True)
    tiles = _grid((r[0] + 34, r[1] + 90, r[2] - 68, 260), 1, 4, 18)
    for rect, item in zip(tiles, [("MODE", y.get("mode", "off")), ("DEVICE", y.get("device", "AUTO")), ("FPS", fmt(y.get("fps"))), ("DETECTIONS", y.get("detections_count", 0))]):
        _metric_tile(img, rect, item[0], str(item[1]), "YOLO real is optional", c)
    _chips(img, (r[0] + 42, r[1] + 410, r[2] - 84, 118), ["Accuracy not verified", "custom_model_trained=NO", "mAP=NOT VERIFIED", "precision/recall=NOT VERIFIED"], c)
    _text(img, f"latency {fmt(y.get('latency_ms'))} ms   model {Path(str(y.get('model') or 'default')).name}", (r[0] + 44, r[1] + 595), 0.68, c["secondary"], 1)


def _page_health(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    items = [
        ("Camera Front", cam_status(s, "front_main"), camera_note(s, "front_main")),
        ("Camera Left", cam_status(s, "rear_left"), camera_note(s, "rear_left")),
        ("Camera Right", cam_status(s, "rear_right"), camera_note(s, "rear_right")),
        ("LiDAR", _lidar(s).get("status", "OFF"), f"packets {_lidar(s).get('packets', 0)}"),
        ("H30", _h30(s).get("status", "OFF"), f"valid {fmt(_h30(s).get('valid_rate'))}"),
        ("G60", _g60(s).get("status", "G60_NO_FIX"), "INFO: indoor no-fix expected"),
        ("YOLO", yolo_status(s), f"device {_yolo(s).get('device', 'AUTO')}"),
        ("Voice USB", _voice(s).get("status", "USB_PRESENT_PROTOCOL_UNKNOWN"), f"baud {_voice(s).get('readable_baud', [])} / no commands"),
    ]
    for rect, item in zip(_grid(r, 2, 4, 20), items):
        _metric_tile(img, rect, item[0], str(item[1]), str(item[2]), c)


def _page_recording(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    rec = s.get("recording") or {}
    _card(img, r, "Recording / Replay / Export", c, border=c["cyan"], glow=True)
    rows = [
        ("MODE", s.get("mode", "LIVE")),
        ("RECORDING", "ON" if rec.get("enabled") else "OFF"),
        ("PATH", Path(str(rec.get("path") or "none")).name),
        ("SAMPLES", rec.get("samples_recorded", 0)),
        ("DATASET", "pseudo labels are not ground truth"),
        ("EXPORT", "ready for reports, not training claims"),
    ]
    for i, (k, v) in enumerate(rows):
        _text(img, k, (r[0] + 48, r[1] + 110 + i * 72), 0.56, c["muted"], 1)
        _text(img, str(v)[:82], (r[0] + 250, r[1] + 110 + i * 72), 0.78, c["text"], 1)


def _page_readiness(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    ready = s.get("readiness") or {}
    truth = s.get("truthfulness") or ready.get("truthfulness") or {}
    _card(img, r, "Field / Dataset / Annotation / Training / Evaluation Readiness", c, border=c["cyan"], glow=True)
    cards = _grid((r[0] + 34, r[1] + 88, r[2] - 68, r[3] - 130), 2, 3, 24)
    items = [
        ("G60 Field Fix", "NOT VERIFIED", "outdoor first fix required"),
        ("LiDAR Open Field", "NOT VERIFIED", "open-field validation required"),
        ("Manual Annotation", "NO", "accepted human labels required"),
        ("Training Ready", "False", "NO_GROUND_TRUTH"),
        ("mAP / PR", "NOT VERIFIED", "evaluation needs ground truth"),
        ("Truthfulness", "ACTIVE", "no fake validation/training/mAP"),
    ]
    for rect, item in zip(cards, items):
        _metric_tile(img, rect, item[0], item[1], item[2], c)
    _chips(img, (r[0] + 44, r[1] + r[3] - 82, r[2] - 88, 60), [
        f"manual_ground_truth={truth.get('manual_ground_truth', False)}",
        f"custom_model_trained={truth.get('custom_model_trained', False)}",
        f"map_verified={truth.get('map_verified', False) or truth.get('mAP_verified', False)}",
    ], c)


def _page_voice(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    voice = _voice(s)
    _card(img, r, "AI Voice USB Read-only Safety Bridge", c, border=c["demo"], glow=True)
    left = (r[0] + 38, r[1] + 96, int(r[2] * 0.46), r[3] - 140)
    right = (left[0] + left[2] + 28, left[1], r[2] - left[2] - 104, left[3])
    _metric_big(img, left, "VOICE USB", "USB PRESENT" if voice.get("candidate_present") else "USB UNKNOWN", "read-only probe / no commands", c["demo"], c)
    rows = [
        ("BY-ID PATH", voice.get("candidate_port") or voice.get("by_id_path") or "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"),
        ("READABLE BAUD", voice.get("readable_baud", [])),
        ("PROTOCOL", "CONFIRMED" if voice.get("protocol_confirmed") else "UNKNOWN"),
        ("READ ONLY", voice.get("read_only", True)),
        ("COMMANDS SENT", voice.get("commands_sent", False)),
        ("CONTROL", "DISABLED"),
        ("ALERT OUTPUT", "DISABLED"),
    ]
    _card(img, right, "VOICE STATUS", c, border=c["cyan"])
    for i, (k, v) in enumerate(rows):
        _text(img, k, (right[0] + 28, right[1] + 82 + i * 54), 0.52, c["muted"], 1)
        _text(img, str(v)[:56], (right[0] + 245, right[1] + 82 + i * 54), 0.68, c["text"], 1)


def _page_demo(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img, r, "Demo / Readiness / Truthfulness", c, border=c["demo"], glow=True)
    _text(img, "DEMO MODE", (r[0] + 42, r[1] + 112), 1.55, c["demo"], 3)
    flags = [
        "simulated_data=True for demo scenes",
        "not_real_world_validation=True",
        "outdoor_g60_first_fix_verified=False",
        "outdoor_lidar_open_field_verified=False",
        "manual_ground_truth=False",
        "custom_model_trained=False",
        "mAP/precision/recall=NOT VERIFIED",
        "voice_protocol_confirmed=False",
    ]
    for i, line in enumerate(flags):
        _text(img, line, (r[0] + 50, r[1] + 190 + i * 54), 0.70, c["text"], 1)


def _camera(img: Any, r: Rect, title: str, key: str, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]], big: bool = False) -> None:
    _card(img, r, title, c, border=c["cyan"] if big else c["border_hot"], glow=big)
    inner = _inner(r, 18, 58)
    frames = s.get("_frames") or {}
    frame = frames.get(key)
    if frame is not None and cv2 is not None:
        try:
            resized = cv2.resize(frame, (inner[2], inner[3]))
            img[inner[1] : inner[1] + inner[3], inner[0] : inner[0] + inner[2]] = resized
        except Exception:
            _camera_placeholder(img, inner, c)
    else:
        _camera_placeholder(img, inner, c)
    cam = (s.get("cameras") or {}).get(key) or {}
    _text(img, f"fps {fmt(cam.get('fps'))}  age {fmt(cam.get('age_ms'))}ms  {cam.get('width','?')}x{cam.get('height','?')}", (r[0] + 22, r[1] + r[3] - 18), 0.46, c["secondary"], 1)


def _camera_placeholder(img: Any, r: Rect, c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w, y + h), c["black"], -1)
    for i in range(0, w, 48):
        cv2.line(img, (x + i, y), (x + i, y + h), c["grid"], 1)
    for j in range(0, h, 48):
        cv2.line(img, (x, y + j), (x + w, y + j), c["grid"], 1)
    cx, cy = x + w // 2, y + h // 2
    cv2.rectangle(img, (cx - 105, cy - 62), (cx + 105, cy + 62), c["border_hot"], 4, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), 42, c["cyan"], 4, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), 14, c["blue"], -1, cv2.LINE_AA)
    _center(img, "NO LIVE FRAME", (cx, cy + 112), 0.92, c["text"], 2)
    _center(img, "HEADLESS / REPLAY PLACEHOLDER", (cx, cy + 152), 0.54, c["secondary"], 1)


def _draw_radar(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    cx, cy = x + w // 2, y + h // 2
    rad = min(w, h) // 2 - 25
    cv2.circle(img, (cx, cy), rad, c["border_hot"], 4, cv2.LINE_AA)
    for frac, label in [(0.25, "0.5m"), (0.5, "1m"), (0.75, "2m")]:
        cv2.circle(img, (cx, cy), int(rad * frac), c["grid"], 2, cv2.LINE_AA)
        _text(img, label, (cx + int(rad * frac) + 5, cy - 5), 0.38, c["muted"], 1)
    for ang, label in [(-90, "FRONT"), (0, "RIGHT"), (90, "BACK"), (180, "LEFT")]:
        a = math.radians(ang)
        p = (int(cx + math.cos(a) * rad), int(cy + math.sin(a) * rad))
        cv2.line(img, (cx, cy), p, c["grid"], 1, cv2.LINE_AA)
        _text(img, label, (p[0] - 24, p[1] + 5), 0.38, c["secondary"], 1)
    nearest = _lidar(s).get("nearest_mm", 600)
    try:
        dist = max(40, min(rad, rad * float(nearest) / 5000.0))
    except Exception:
        dist = rad * 0.55
    p = (cx, int(cy - dist))
    cv2.circle(img, p, 24, c["danger"], -1, cv2.LINE_AA)
    cv2.circle(img, p, 46, c["warn"], 3, cv2.LINE_AA)
    _center(img, f"{nearest} mm", (cx, cy + rad + 32), 0.78, c["danger"], 2)


def _draw_attitude(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    h30 = _h30(s)
    x, y, w, h = r
    cx, cy = x + w // 2, y + h // 2
    radius = min(w, h) // 2 - 25
    cv2.circle(img, (cx, cy), radius, c["border_hot"], 5, cv2.LINE_AA)
    pitch = safe_float(h30.get("pitch_deg"), 0.0)
    roll = math.radians(safe_float(h30.get("roll_deg"), 0.0))
    offset = max(-radius * 0.55, min(radius * 0.55, pitch * 4.0))
    length = int(radius * 0.95)
    dx, dy = math.cos(roll) * length, math.sin(roll) * length
    p1 = (int(cx - dx), int(cy + offset - dy))
    p2 = (int(cx + dx), int(cy + offset + dy))
    cv2.line(img, p1, p2, c["cyan"], 8, cv2.LINE_AA)
    cv2.line(img, (cx - 60, cy), (cx - 15, cy), c["text"], 3, cv2.LINE_AA)
    cv2.line(img, (cx + 15, cy), (cx + 60, cy), c["text"], 3, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), 5, c["text"], -1, cv2.LINE_AA)
    _center(img, f"PITCH {fmt(h30.get('pitch_deg'))}", (cx, y + h - 52), 0.64, c["text"], 2)
    _center(img, f"ROLL {fmt(h30.get('roll_deg'))}", (cx, y + h - 22), 0.58, c["secondary"], 1)


def _draw_compass(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    h30 = _h30(s)
    x, y, w, h = r
    cx, cy = x + w // 2, y + h // 2
    rad = min(w, h) // 2 - 30
    cv2.circle(img, (cx, cy), rad, c["border_hot"], 5, cv2.LINE_AA)
    for ang, label in [(270, "N"), (0, "E"), (90, "S"), (180, "W")]:
        a = math.radians(ang)
        _center(img, label, (int(cx + math.cos(a) * (rad - 18)), int(cy + math.sin(a) * (rad - 18))), 0.52, c["text"], 1)
    yaw = math.radians(safe_float(h30.get("yaw_deg"), 0.0) - 90)
    cv2.arrowedLine(img, (cx, cy), (int(cx + math.cos(yaw) * (rad - 38)), int(cy + math.sin(yaw) * (rad - 38))), c["demo"], 6, cv2.LINE_AA, tipLength=0.18)
    _center(img, "YAW DISPLAY ONLY", (cx, y + h - 38), 0.56, c["warn"], 2)


def _draw_gnss_wait(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w, y + h), c["black"], -1)
    for i in range(0, w, 44):
        cv2.line(img, (x + i, y), (x + i, y + h), c["grid"], 1)
    for j in range(0, h, 44):
        cv2.line(img, (x, y + j), (x + w, y + j), c["grid"], 1)
    cx, cy = x + w // 2, y + h // 2
    cv2.line(img, (cx - 42, cy), (cx + 42, cy), c["cyan"], 2, cv2.LINE_AA)
    cv2.line(img, (cx, cy - 42), (cx, cy + 42), c["cyan"], 2, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), 72, c["border_hot"], 2, cv2.LINE_AA)
    _center(img, "WAITING FOR OPEN SKY", (cx, cy + 118), 0.66, c["no_fix"], 2)
    _center(img, "NO FIX · NO RISK CONTRIBUTION", (cx, cy + 150), 0.48, c["secondary"], 1)


def _metric_big(img: Any, r: Rect, title: str, value: str, sub: str, color: Tuple[int, int, int], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img, r, title, c, border=color)
    _text(img, value, (r[0] + 30, r[1] + 115), 1.30, color, 3)
    _text(img, sub, (r[0] + 32, r[1] + 172), 0.64, c["secondary"], 1)


def _metric_tile(img: Any, r: Rect, title: str, value: str, sub: str, c: Dict[str, Tuple[int, int, int]]) -> None:
    color = status_color(value, c)
    _card(img, r, title, c, border=color)
    _text(img, value[:24], (r[0] + 24, r[1] + 100), 1.02, color, 2)
    _text(img, sub[:42], (r[0] + 24, r[1] + 150), 0.54, c["secondary"], 1)


def _flow_node(img: Any, r: Rect, title: str, value: str, color: Tuple[int, int, int], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img, r, title, c, border=color)
    _center(img, value[:24], (r[0] + r[2] // 2, r[1] + r[3] // 2 + 20), 0.58, color, 2)


def _mini_panel(img: Any, r: Rect, title: str, c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img, r, title, c, border=c["border_hot"])


def _card(img: Any, r: Rect, title: str, c: Dict[str, Tuple[int, int, int]], border: Tuple[int, int, int] | None = None, glow: bool = False) -> None:
    x, y, w, h = r
    if glow:
        cv2.rectangle(img, (x - 4, y - 4), (x + w + 4, y + h + 4), border or c["cyan"], 1, cv2.LINE_AA)
    cv2.rectangle(img, (x, y), (x + w, y + h), c["panel"], -1)
    cv2.rectangle(img, (x + 1, y + 1), (x + w - 1, y + h - 1), c["tile"], 1, cv2.LINE_AA)
    cv2.line(img, (x, y), (x + w, y), border or c["border"], 2, cv2.LINE_AA)
    cv2.rectangle(img, (x, y), (x + w, y + 46), c["panel_alt"], -1)
    _text(img, title.upper(), (x + 18, y + 31), 0.48, c["secondary"], 1)


def _glass(img: Any, r: Rect, c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w, y + h), c["panel"], -1)
    cv2.rectangle(img, (x, y), (x + w, y + h), c["border"], 1, cv2.LINE_AA)


def _pill(img: Any, r: Rect, text: str, color: Tuple[int, int, int], c: Dict[str, Tuple[int, int, int]], scale: float = 0.48, thick: int = 1) -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w, y + h), c["black"], -1)
    cv2.rectangle(img, (x, y), (x + w, y + h), color, 2, cv2.LINE_AA)
    _center(img, text, (x + w // 2, y + h // 2 + 6), scale, color, thick)


def _chips(img: Any, r: Rect, values: Iterable[Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    px, py = x, y
    for value in list(values)[:10]:
        text = str(value)
        tw = min(w, max(96, 22 + len(text) * 10))
        if px + tw > x + w:
            px, py = x, py + 38
        if py + 30 > y + h:
            break
        col = status_color(text, c)
        cv2.rectangle(img, (px, py), (px + tw, py + 30), c["black"], -1)
        cv2.rectangle(img, (px, py), (px + tw, py + 30), col, 1, cv2.LINE_AA)
        _text(img, text[:24], (px + 10, py + 21), 0.42, col, 1)
        px += tw + 10


def _text(img: Any, text: str, pos: Tuple[int, int], scale: float, color: Tuple[int, int, int], thick: int = 1) -> None:
    cv2.putText(img, str(text), pos, cv2.FONT_HERSHEY_DUPLEX, scale, color, thick, cv2.LINE_AA)


def _center(img: Any, text: str, center: Tuple[int, int], scale: float, color: Tuple[int, int, int], thick: int = 1) -> None:
    (w, h), _ = cv2.getTextSize(str(text), cv2.FONT_HERSHEY_DUPLEX, scale, thick)
    _text(img, text, (center[0] - w // 2, center[1] + h // 2), scale, color, thick)


def _inner(r: Rect, pad: int, title: int) -> Rect:
    return (r[0] + pad, r[1] + title, r[2] - pad * 2, r[3] - title - pad)


def _cols(r: Rect, n: int, gap: int) -> List[Rect]:
    x, y, w, h = r
    cw = (w - gap * (n - 1)) // n
    return [(x + i * (cw + gap), y, cw if i < n - 1 else w - i * (cw + gap), h) for i in range(n)]


def _rows(r: Rect, n: int, gap: int) -> List[Rect]:
    x, y, w, h = r
    rh = (h - gap * (n - 1)) // n
    return [(x, y + i * (rh + gap), w, rh if i < n - 1 else h - i * (rh + gap)) for i in range(n)]


def _grid(r: Rect, rows: int, cols: int, gap: int) -> List[Rect]:
    out: List[Rect] = []
    for row in _rows(r, rows, gap):
        out.extend(_cols(row, cols, gap))
    return out


def _lidar(s: Dict[str, Any]) -> Dict[str, Any]:
    return s.get("lidar") or {}


def _h30(s: Dict[str, Any]) -> Dict[str, Any]:
    return s.get("h30") or {}


def _g60(s: Dict[str, Any]) -> Dict[str, Any]:
    return s.get("g60") or {}


def _yolo(s: Dict[str, Any]) -> Dict[str, Any]:
    return s.get("yolo") or {}


def _voice(s: Dict[str, Any]) -> Dict[str, Any]:
    return s.get("voice") or {"status": "USB_PRESENT_PROTOCOL_UNKNOWN", "read_only": True, "commands_sent": False}


def yolo_status(s: Dict[str, Any]) -> str:
    y = _yolo(s)
    if str(y.get("error") or ""):
        return "ERROR"
    mode = str(y.get("mode") or "off").upper()
    if mode == "REAL":
        return "OK"
    if mode == "MOCK":
        return "DEMO"
    return "OFF"


def cam_status(s: Dict[str, Any], name: str) -> str:
    cam = (s.get("cameras") or {}).get(name) or {}
    if cam.get("opened") is True:
        return "OK"
    if cam.get("stale"):
        return "STALE"
    return "OFF"


def camera_note(s: Dict[str, Any], name: str) -> str:
    cam = (s.get("cameras") or {}).get(name) or {}
    return f"fps {fmt(cam.get('fps'))} age {fmt(cam.get('age_ms'))}ms"


def safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except Exception:
        return default


def num(v: Any) -> float:
    return safe_float(v, 0.0)


def fmt(v: Any) -> str:
    if v is None:
        return "n/a"
    try:
        return f"{float(v):.1f}"
    except Exception:
        return str(v)
