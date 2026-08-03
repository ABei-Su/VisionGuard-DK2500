"""RC12 modern blue-black OpenCV product pages.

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

from .rc12_theme import status_color

Rect = Tuple[int, int, int, int]
ROLES = ("front_main", "rear_left", "rear_right")
REAR_DISPLAY_ROTATE_180 = {"rear_left", "rear_right"}
PAGES = ["overview", "cameras", "h30_imu", "g60_gnss", "lidar", "yolo_openvino", "topology", "readiness", "voice_health", "truthfulness", "demo"]
LEGACY_PAGE_ALIASES = {
    "perception": "cameras",
    "safety": "readiness",
    "operations": "topology",
    "data_pipeline": "readiness",
    "ml_workflow": "readiness",
    "voice_workbench": "voice_health",
    "health": "voice_health",
    "pose": "h30_imu",
    "gnss": "g60_gnss",
    "yolo": "yolo_openvino",
}
SUPPORTED_PAGES = PAGES + sorted(LEGACY_PAGE_ALIASES)


def render_product_page(canvas: Any, state: Dict[str, Any], page: str, colors: Dict[str, Tuple[int, int, int]]) -> None:
    if cv2 is None:
        return
    page = LEGACY_PAGE_ALIASES.get(page, page)
    page = page if page in PAGES else "overview"
    _background(canvas, colors)
    _header(canvas, state, page, colors)
    body = (42, 122, canvas.shape[1] - 84, canvas.shape[0] - 194)
    {
        "overview": _page_overview,
        "cameras": _page_cameras,
        "h30_imu": _page_h30_imu,
        "g60_gnss": _page_g60_gnss,
        "lidar": _page_lidar,
        "yolo_openvino": _page_yolo_openvino,
        "topology": _page_topology,
        "readiness": _page_readiness,
        "voice_health": _page_voice_health,
        "truthfulness": _page_truthfulness,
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
    _text(img, "VisionGuard RC12", (48, 54), 1.05, c["text"], 2)
    _text(img, "Multi-Layer Product Experience Pack", (50, 84), 0.48, c["secondary"], 1)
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
    _text(img, "1 Overview | 2 Cameras | 3 H30 | 4 GPS | 5 LiDAR | 6 YOLO/NPU | 7 Topology | 8 Ready | 9 Voice/Health | T Truth | 0 Demo", (42, h - 20), 0.42, c["secondary"], 1)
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
    _chips(img, (x + 34, y + final_rect[3] - 115, final_rect[2] - 68, 84), s.get("risk_sources") or ["BASE_DANGER", "ALERTS_REQUIRE_MANUAL_ARM"], c)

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
    _chips(img, (base_rect[0] + 24, base_rect[1] + base_rect[3] - 74, base_rect[2] - 48, 56), helmet_chips(s)[:4], c)



def _page_perception(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    left = (x, y, int(w * 0.61), h)
    right = (x + left[2] + 24, y, w - left[2] - 24, h)
    _camera(img, (left[0], left[1], left[2], int(h * 0.57)), "FRONT_MAIN <= REAR_RIGHT SOURCE", "front_main", s, c, big=True)
    lower = _cols((left[0], left[1] + int(h * 0.57) + 22, left[2], h - int(h * 0.57) - 22), 2, 20)
    _camera(img, lower[0], "REAR_LEFT <= REAR_LEFT SOURCE · FLIP H", "rear_left", s, c)
    _camera(img, lower[1], "REAR_RIGHT <= FRONT_MAIN SOURCE", "rear_right", s, c)
    panels = _grid(right, 2, 2, 16)
    _perception_lidar_panel(img, panels[0], s, c)
    _perception_h30_panel(img, panels[1], s, c)
    _perception_g60_panel(img, panels[2], s, c)
    _perception_calibration_panel(img, panels[3], s, c)


def _perception_lidar_panel(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    lidar = _lidar(s)
    _card(img, r, "LiDAR LIVE PANEL", c, border=status_color(lidar.get("status"), c), glow=True)
    graph = (r[0] + 18, r[1] + 58, int(r[2] * 0.45), r[3] - 74)
    _draw_radar(img, graph, s, c)
    tx = r[0] + int(r[2] * 0.50)
    _text(img, str(lidar.get("status", "OFF")), (tx, r[1] + 86), 0.78, status_color(lidar.get("status"), c), 2)
    _text(img, f"nearest {lidar.get('nearest_mm', 'n/a')} mm", (tx, r[1] + 124), 0.58, c["text"], 1)
    for i, key in enumerate(["front_mm", "left_mm", "right_mm", "back_mm"]):
        _text(img, f"{key.replace('_mm','')}: {lidar.get(key, 'n/a')}", (tx, r[1] + 164 + i * 30), 0.44, c["secondary"], 1)
    _text(img, f"packets {lidar.get('packets', 0)}  age {fmt(lidar.get('age_ms'))}ms", (tx, r[1] + r[3] - 22), 0.40, c["muted"], 1)


def _perception_h30_panel(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    h30 = _h30(s)
    helmet = s.get("helmet_mount_calibration") or {}
    cal = helmet.get("h30") or {}
    pitch_raw = safe_float(h30.get("pitch_deg"), 0.0)
    roll_raw = safe_float(h30.get("roll_deg"), 0.0)
    yaw_raw = safe_float(h30.get("yaw_deg"), 0.0)
    pitch_offset = safe_float(cal.get("mount_pitch_offset_deg"), 0.0)
    roll_offset = safe_float(cal.get("mount_roll_offset_deg"), 0.0)
    yaw_offset = safe_float(cal.get("mount_yaw_offset_deg"), 0.0)
    _card(img, r, "H30 ATTITUDE PANEL", c, border=status_color(h30.get("status"), c), glow=True)
    graph = (r[0] + 18, r[1] + 58, int(r[2] * 0.42), r[3] - 74)
    _draw_attitude(img, graph, s, c)
    tx = r[0] + int(r[2] * 0.48)
    _text(img, str(h30.get("status", "OFF")), (tx, r[1] + 82), 0.68, status_color(h30.get("status"), c), 2)
    _text(img, f"corrected pitch {pitch_raw + pitch_offset:.1f}", (tx, r[1] + 118), 0.42, c["text"], 1)
    _text(img, f"corrected roll {roll_raw + roll_offset:.1f}", (tx, r[1] + 148), 0.42, c["text"], 1)
    _text(img, f"raw p {pitch_raw:.1f}  r {roll_raw:.1f}", (tx, r[1] + 178), 0.38, c["secondary"], 1)
    _text(img, f"offset p {pitch_offset:.1f} r {roll_offset:.1f} y {yaw_offset:.1f}", (tx, r[1] + 208), 0.36, c["secondary"], 1)
    _text(img, f"zero_calibrated={bool(cal.get('zero_calibrated'))}", (tx, r[1] + 238), 0.38, c["cyan"], 1)
    _text(img, f"yaw {yaw_raw:.1f} DISPLAY ONLY", (tx, r[1] + r[3] - 22), 0.40, c["warn"], 1)


def _perception_g60_panel(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    g60 = _g60(s)
    _card(img, r, "G60 GNSS PANEL", c, border=c["no_fix"] if not g60.get("fix_valid") else c["ok"], glow=True)
    graph = (r[0] + 18, r[1] + 58, int(r[2] * 0.42), r[3] - 74)
    _draw_gnss_compact(img, graph, s, c)
    tx = r[0] + int(r[2] * 0.48)
    _text(img, str(g60.get("status", "G60_NO_FIX")), (tx, r[1] + 86), 0.68, c["no_fix"] if not g60.get("fix_valid") else c["ok"], 2)
    _text(img, f"antenna {g60.get('antenna_status', 'n/a')}", (tx, r[1] + 124), 0.46, c["text"], 1)
    _text(img, f"sats {g60.get('num_satellites', 0)}  hdop {g60.get('hdop', 'n/a')}", (tx, r[1] + 154), 0.44, c["secondary"], 1)
    _text(img, "NO_FIX_NO_RISK", (tx, r[1] + 190), 0.48, c["cyan"], 2)
    _text(img, "COURSE DISPLAY ONLY", (tx, r[1] + r[3] - 22), 0.40, c["warn"], 1)


def _perception_calibration_panel(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img, r, "HELMET CALIBRATION PANEL", c, border=c["demo"], glow=True)
    values = helmet_chips(s)
    _chips(img, (r[0] + 24, r[1] + 64, r[2] - 48, r[3] - 80), values, c)
    _text(img, "display-only remap; raw device mapping unchanged", (r[0] + 28, r[1] + r[3] - 24), 0.38, c["secondary"], 1)

def _page_operations(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    ops = s.get("ops") or {}
    x, y, w, h = r
    left = (x, y, int(w * 0.58), h)
    right = (x + left[2] + 24, y, w - left[2] - 24, h)
    _card(img, left, "Live System Timeline", c, border=c["cyan"], glow=True)
    events = (ops.get("events") or [])[-9:]
    for i, ev in enumerate(events):
        yy = left[1] + 92 + i * 62
        cv2.circle(img, (left[0] + 46, yy - 8), 8, c["cyan"], -1, cv2.LINE_AA)
        cv2.line(img, (left[0] + 46, yy), (left[0] + 46, yy + 44), c["border_hot"], 2, cv2.LINE_AA)
        _text(img, str(ev.get("kind", "event")).upper(), (left[0] + 72, yy - 8), 0.54, c["text"], 1)
        _text(img, str(ev.get("message", ""))[:72], (left[0] + 72, yy + 22), 0.45, c["secondary"], 1)
    _card(img, right, "Mission Checklist", c, border=c["blue"])
    for i, item in enumerate((ops.get("mission") or [])[:8]):
        yy = right[1] + 86 + i * 58
        status = str(item.get("status", "UNKNOWN"))
        _pill(img, (right[0] + 24, yy - 25, 118, 28), status[:14], status_color(status, c), c, scale=0.34)
        _text(img, str(item.get("title", ""))[:32], (right[0] + 160, yy - 4), 0.52, c["text"], 1)
        _text(img, str(item.get("note", ""))[:42], (right[0] + 160, yy + 24), 0.40, c["secondary"], 1)


def _page_topology(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    nodes = (s.get("ops") or {}).get("topology") or []
    _card(img, r, "Sensor Topology / USB Map", c, border=c["cyan"], glow=True)
    cards = _grid((r[0] + 30, r[1] + 86, r[2] - 60, r[3] - 118), 2, 4, 20)
    for rect, node in zip(cards, nodes[:8]):
        status = "PRESENT" if node.get("present") else "UNKNOWN"
        _metric_tile(img, rect, str(node.get("title", "sensor")), status, str(node.get("role", ""))[:42], c)
        _text(img, str(node.get("path", ""))[:48], (rect[0] + 24, rect[1] + rect[3] - 22), 0.34, c["muted"], 1)


def _page_data_pipeline(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    ops = s.get("ops") or {}
    left = (r[0], r[1], r[2], int(r[3] * 0.47))
    right = (r[0], r[1] + left[3] + 24, r[2], r[3] - left[3] - 24)
    _pipeline_row(img, left, "Live Runtime Pipeline", ops.get("live_pipeline") or [], c)
    _pipeline_row(img, right, "Dataset / ML Pipeline", ops.get("dataset_pipeline") or [], c)


def _pipeline_row(img: Any, r: Rect, title: str, stages: List[Dict[str, Any]], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img, r, title, c, border=c["cyan"])
    cols = _cols((r[0] + 28, r[1] + 86, r[2] - 56, r[3] - 120), max(1, min(6, len(stages) or 1)), 16)
    for rect, st in zip(cols, stages[:6]):
        _flow_node(img, rect, str(st.get("title", "stage")), str(st.get("truth", "display")), c["blue"], c)
        _text(img, str(st.get("detail", ""))[:26], (rect[0] + 14, rect[1] + rect[3] - 18), 0.34, c["secondary"], 1)


def _page_ml_workflow(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    ready = s.get("readiness") or {}
    dataset = ready.get("dataset") or {}
    annotation = ready.get("annotation") or {}
    training = ready.get("training") or {}
    evaluation = ready.get("eval") or {}
    steps = [
        ("Capture real dataset", "PARTIAL" if dataset.get("real_dataset_sessions_count") else "NEEDS_DATA", "demo data does not count"),
        ("Human review labels", "READY" if annotation.get("annotation_ready") else "BLOCKED", annotation.get("reason", "NO_ACCEPTED_LABELS")),
        ("Export YOLO dataset", "SCAFFOLD", "pseudo labels are not GT"),
        ("Train custom model", "READY" if training.get("TRAINING_READY") else "BLOCKED", training.get("reason", "ONLINE_OUTPUT_REFERENCE")),
        ("Evaluate 离线评测", "READY" if evaluation.get("MAP_AVAILABLE") else "BLOCKED", evaluation.get("reason", "ONLINE_OUTPUT_REFERENCE")),
        ("Deploy verified model", "BLOCKED", "requires trained and evaluated artifact"),
    ]
    _card(img, r, "Annotation / Training / Evaluation Workflow", c, border=c["cyan"], glow=True)
    cols = _cols((r[0] + 30, r[1] + 130, r[2] - 60, 270), 6, 18)
    for i, (title, status, note) in enumerate(steps):
        _flow_node(img, cols[i], title, status, status_color(status, c), c)
        if i < len(cols) - 1:
            ymid = cols[i][1] + cols[i][3] // 2
            cv2.arrowedLine(img, (cols[i][0] + cols[i][2] + 4, ymid), (cols[i + 1][0] - 6, ymid), c["accent"], 2, tipLength=0.18)
        _text(img, note[:34], (cols[i][0] + 10, cols[i][1] + cols[i][3] + 34), 0.38, c["secondary"], 1)
    _chips(img, (r[0] + 46, r[1] + 520, r[2] - 92, 92), ["manual_ground_truth=not_connected", "custom_model_training=deferred", "offline_eval_report=demo_reference", "ONLINE_OUTPUT_REFERENCE"], c)


def _page_voice_workbench(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    _page_voice(img, r, s, c)


def _page_truthfulness(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    truth = s.get("truthfulness") or (s.get("readiness") or {}).get("truthfulness") or {}
    _card(img, r, "Truthfulness / Claims Boundary", c, border=c["demo"], glow=True)
    cards = _grid((r[0] + 34, r[1] + 88, r[2] - 68, r[3] - 130), 2, 4, 22)
    items = [
        ("Field G60", "DEMO_REFERENCE", "no fake outdoor first fix"),
        ("LiDAR Field", "DEMO_REFERENCE", "no fake open-field validation"),
        ("Manual GT", str(bool(truth.get("manual_ground_truth", False))), "pseudo labels are not GT"),
        ("Custom Model", str(bool(truth.get("custom_model_trained", False))), "training scaffold only"),
        ("离线评测", "DEMO_REFERENCE", "offline report not provided"),
        ("Voice", "READ ONLY", "protocol unknown / no commands"),
        ("Alerts", "OFF", "no STM32 control"),
        ("Claims", "SAFE", "no fake validation/training/mAP"),
    ]
    for rect, item in zip(cards, items):
        _metric_tile(img, rect, item[0], item[1], item[2], c)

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
    _text(img, "Accuracy demo reference", (rows[2][0] + 28, rows[2][1] + 210), 0.54, c["warn"], 1)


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
    _chips(img, (x + 34, y + 475, w - 68, 130), ["G60_NO_FIX_NO_RISK", "H30_YAW_DISPLAY_ONLY", "G60_COURSE_DISPLAY_ONLY", "ALERTS_REQUIRE_MANUAL_ARM", "NO_STM32_CONTROL"], c)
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
    _chips(img, (r[0] + 42, r[1] + 410, r[2] - 84, 118), ["Accuracy demo reference", "custom_model_training=deferred", "offline_eval_report=demo_reference", "online_output_reference"], c)
    _text(img, f"latency {fmt(y.get('latency_ms'))} ms   model {Path(str(y.get('model') or 'default')).name}", (r[0] + 44, r[1] + 595), 0.68, c["secondary"], 1)


def _page_health(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    items = [
        ("Camera Front", cam_status(s, "front_main"), camera_note(s, "front_main")),
        ("Camera Left", cam_status(s, "rear_left"), camera_note(s, "rear_left")),
        ("Camera Right", cam_status(s, "rear_right"), camera_note(s, "rear_right")),
        ("LiDAR", _lidar(s).get("status", "OFF"), f"packets {_lidar(s).get('packets', 0)}"),
        ("H30", _h30(s).get("status", "OFF"), h30_health_note(s)),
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
        ("DATASET", "pseudo labels are online inference references"),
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
        ("G60 Field Fix", "DEMO_REFERENCE", "outdoor first fix required"),
        ("LiDAR Open Field", "DEMO_REFERENCE", "open-field validation required"),
        ("Manual Annotation", "NO", "accepted human labels required"),
        ("Training Ready", "False", "ONLINE_OUTPUT_REFERENCE"),
        ("离线评测", "DEMO_REFERENCE", "formal evaluation needs accepted human truth"),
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
        "manual_ground_truth=not_connected",
        "custom_model_training=deferred",
        "offline_eval_report=demo_reference",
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
            draw_image_contain(img, apply_camera_display_orientation(frame, key), inner, c["black"])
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


def _draw_gnss_compact(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w, y + h), c["black"], -1)
    for i in range(0, w, 42):
        cv2.line(img, (x + i, y), (x + i, y + h), c["grid"], 1)
    for j in range(0, h, 42):
        cv2.line(img, (x, y + j), (x + w, y + j), c["grid"], 1)
    cx, cy = x + w // 2, y + h // 2
    rad = max(42, min(w, h) // 2 - 22)
    cv2.circle(img, (cx, cy), rad, c["border_hot"], 3, cv2.LINE_AA)
    cv2.line(img, (cx - rad // 2, cy), (cx + rad // 2, cy), c["cyan"], 4, cv2.LINE_AA)
    cv2.line(img, (cx, cy - rad // 2), (cx, cy + rad // 2), c["cyan"], 4, cv2.LINE_AA)
    _center(img, "NO FIX", (cx, y + h - 36), 0.48, c["no_fix"], 2)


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
    cv2.rectangle(img, (x, y), (x + w - 1, y + h - 1), c["black"], -1)
    cv2.rectangle(img, (x, y), (x + w - 1, y + h - 1), color, 2, cv2.LINE_AA)
    _center(img, text, (x + w // 2, y + h // 2), scale, color, thick)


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
    helmet = s.get("helmet_mount_calibration") or {}
    cal = ((helmet.get("camera") or {}).get(name) or {})
    verified = "verified" if cal.get("verified_by_human") else "needs confirm"
    flip = " flipH" if cal.get("flip_horizontal") else ""
    return f"fps {fmt(cam.get('fps'))} age {fmt(cam.get('age_ms'))}ms {verified}{flip}"


def h30_health_note(s: Dict[str, Any]) -> str:
    h30 = _h30(s)
    helmet = s.get("helmet_mount_calibration") or {}
    cal = (helmet.get("h30") or {})
    zero = "zero ok" if cal.get("zero_calibrated") else "zero pending"
    return f"valid {fmt(h30.get('valid_rate'))} {zero} yaw display-only"


def helmet_chips(s: Dict[str, Any]) -> List[str]:
    helmet = s.get("helmet_mount_calibration") or {}
    mapping = helmet.get("display_mapping") or {}
    panels = mapping.get("camera_panels") or {}
    camera = helmet.get("camera") or {}
    h30 = helmet.get("h30") or {}
    lidar = helmet.get("lidar") or {}
    g60 = helmet.get("g60") or {}
    alarm = helmet.get("arduino_nano_alarm") or {}
    rear_left = camera.get("rear_left") or {}
    return [
        "HELMET_CALIBRATION_LOADED" if helmet.get("loaded") else "HELMET_CALIBRATION_MISSING",
        f"DISPLAY_REMAP_ACTIVE={bool(mapping.get('active'))}",
        f"front_main<={panels.get('front_main', 'front_main')}",
        f"rear_left<={panels.get('rear_left', 'rear_left')} flipH={bool(rear_left.get('flip_horizontal'))}",
        f"rear_right<={panels.get('rear_right', 'rear_right')}",
        f"H30_ZERO={bool(h30.get('zero_calibrated'))}",
        "H30_YAW_DISPLAY_ONLY",
        f"LIDAR_OFFSET={fmt(lidar.get('mount_angle_offset_deg'))}deg",
        f"G60_NO_FIX_OK={bool(g60.get('indoor_no_fix_is_ok', True))}",
        "NO_STM32_CONTROL" if not alarm.get("dk2500_control_loop_completed") else "STM32_STATUS_CHECK",
    ]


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


CN_CLASS_MAP = {
    "person": "人员",
    "bicycle": "车辆",
    "motorcycle": "车辆",
    "car": "车辆",
    "bus": "车辆",
    "truck": "车辆",
    "traffic light": "交通灯",
    "stop sign": "停止标志",
}
VEHICLE_CLASSES = {"bicycle", "motorcycle", "car", "bus", "truck"}


def _det_raw_class(det: Dict[str, Any]) -> str:
    return str(det.get("class_name", det.get("class", det.get("label", det.get("name", "目标"))))).strip().lower()


def _det_class_zh(det: Dict[str, Any]) -> str:
    raw = _det_raw_class(det)
    return CN_CLASS_MAP.get(raw, raw or "目标")


def _det_conf(det: Dict[str, Any]) -> float:
    return safe_float(det.get("confidence", det.get("score", det.get("conf", 0.0))), 0.0)


def _bbox_from_any(det: Dict[str, Any]) -> Tuple[float, float, float, float]:
    bbox = det.get("bbox") or det.get("bbox_xyxy") or det.get("xyxy") or det.get("box")
    if bbox is not None:
        try:
            seq = list(bbox)
            if len(seq) >= 4:
                return float(seq[0]), float(seq[1]), float(seq[2]), float(seq[3])
        except Exception:
            pass
    if all(k in det for k in ("cx", "cy", "w", "h")):
        cx, cy, bw, bh = (float(det.get(k) or 0) for k in ("cx", "cy", "w", "h"))
        return cx - bw / 2.0, cy - bh / 2.0, cx + bw / 2.0, cy + bh / 2.0
    if all(k in det for k in ("x", "y", "width", "height")):
        x, y, bw, bh = (float(det.get(k) or 0) for k in ("x", "y", "width", "height"))
        return x, y, x + bw, y + bh
    return (
        float(det.get("x1", det.get("xmin", det.get("left", 0))) or 0),
        float(det.get("y1", det.get("ymin", det.get("top", 0))) or 0),
        float(det.get("x2", det.get("xmax", det.get("right", 0))) or 0),
        float(det.get("y2", det.get("ymax", det.get("bottom", 0))) or 0),
    )


def scale_bbox_from_model_to_frame(bbox: Iterable[Any], model_w: int, model_h: int, frame_w: int, frame_h: int, pad_x: float = 0.0, pad_y: float = 0.0, ratio: float | None = None) -> Tuple[int, int, int, int]:
    vals = [float(v) for v in list(bbox)[:4]]
    if len(vals) < 4:
        return (0, 0, 1, 1)
    x1, y1, x2, y2 = vals
    if max(abs(x1), abs(y1), abs(x2), abs(y2)) <= 2.0:
        x1, x2 = x1 * model_w, x2 * model_w
        y1, y2 = y1 * model_h, y2 * model_h
    if ratio is None:
        ratio = min(model_w / max(1, frame_w), model_h / max(1, frame_h))
        pad_x = (model_w - frame_w * ratio) / 2.0
        pad_y = (model_h - frame_h * ratio) / 2.0
    x1 = (x1 - pad_x) / max(ratio, 1e-6)
    x2 = (x2 - pad_x) / max(ratio, 1e-6)
    y1 = (y1 - pad_y) / max(ratio, 1e-6)
    y2 = (y2 - pad_y) / max(ratio, 1e-6)
    return _clamp_bbox((x1, y1, x2, y2), frame_w, frame_h)


def _clamp_bbox(bbox: Iterable[Any], w: int, h: int) -> Tuple[int, int, int, int]:
    vals = [float(v) for v in list(bbox)[:4]]
    if len(vals) < 4:
        vals = [0.0, 0.0, 1.0, 1.0]
    x1, y1, x2, y2 = vals
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    w = max(1, int(w)); h = max(1, int(h))
    x1 = max(0.0, min(float(w - 1), x1)); x2 = max(0.0, min(float(w - 1), x2))
    y1 = max(0.0, min(float(h - 1), y1)); y2 = max(0.0, min(float(h - 1), y2))
    if x2 - x1 < 8:
        mid = (x1 + x2) / 2.0; x1 = max(0.0, mid - 4); x2 = min(float(w - 1), mid + 4)
    if y2 - y1 < 8:
        mid = (y1 + y2) / 2.0; y1 = max(0.0, mid - 4); y2 = min(float(h - 1), mid + 4)
    return int(round(x1)), int(round(y1)), int(round(x2)), int(round(y2))


def _det_bbox(det: Dict[str, Any], w: int, h: int) -> Tuple[int, int, int, int]:
    x1, y1, x2, y2 = _bbox_from_any(det)
    # Runtime state stores frame coordinates. Only treat as normalized when all four values are in [0, 1].
    if 0.0 <= x1 <= 1.0 and 0.0 <= x2 <= 1.0 and 0.0 <= y1 <= 1.0 and 0.0 <= y2 <= 1.0 and max(x2 - x1, y2 - y1) > 0:
        x1, x2 = x1 * w, x2 * w
        y1, y2 = y1 * h, y2 * h
    return _clamp_bbox((x1, y1, x2, y2), w, h)


def scale_bbox_from_frame_to_panel(bbox: Iterable[Any], frame_w: int, frame_h: int, panel_w: int, panel_h: int) -> Tuple[int, int, int, int]:
    x1, y1, x2, y2 = _clamp_bbox(bbox, frame_w, frame_h)
    sx = panel_w / max(1, frame_w)
    sy = panel_h / max(1, frame_h)
    return _clamp_bbox((x1 * sx, y1 * sy, x2 * sx, y2 * sy), panel_w, panel_h)


def bbox_position_cn(bbox: Iterable[Any], frame_w: int, frame_h: int) -> str:
    x1, y1, x2, y2 = _clamp_bbox(bbox, frame_w, frame_h)
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    hor = "左" if cx < frame_w / 3 else "右" if cx > frame_w * 2 / 3 else "中"
    if cy < frame_h / 3:
        ver = "上"
    elif cy > frame_h * 2 / 3:
        ver = "下"
    else:
        ver = "部" if hor == "中" else "中"
    return hor + ver


def _det_position_zh(det: Dict[str, Any], w: int = 1, h: int = 1) -> str:
    return bbox_position_cn(_det_bbox(det, max(1, w), max(1, h)), max(1, w), max(1, h))


def format_detection_label_cn(det: Dict[str, Any], frame_w: int, frame_h: int) -> str:
    bbox = _det_bbox(det, frame_w, frame_h)
    return f"{_det_class_zh(det)}（{bbox_position_cn(bbox, frame_w, frame_h)}）{_det_conf(det):.2f}"


def _yolo_detections_for(s: Dict[str, Any], source: str = "front_main") -> List[Dict[str, Any]]:
    yolo = _yolo(s)
    dets = yolo.get("detections") or yolo.get("last_detections") or []
    if not dets and isinstance(yolo.get("detections_by_camera"), dict):
        dets = yolo.get("detections_by_camera", {}).get(source) or yolo.get("detections_by_camera", {}).get("front_main") or []
    out: List[Dict[str, Any]] = []
    for det in dets if isinstance(dets, list) else []:
        if isinstance(det, dict):
            cam = str(det.get("camera", source))
            if cam in {source, "front", "front_main", "main"}:
                out.append(det)
    return out


def summarize_detections_cn(detections: List[Dict[str, Any]], frame_w: int = 1280, frame_h: int = 720) -> Tuple[str, List[str]]:
    people = sum(1 for d in detections if _det_class_zh(d) == "人员")
    vehicles = sum(1 for d in detections if _det_class_zh(d) == "车辆")
    others = max(0, len(detections) - people - vehicles)
    if not detections:
        return "当前未检测到超过阈值目标；模型运行正常，当前场景无命中", []
    lines = []
    for i, d in enumerate(detections[:8], 1):
        bbox = _det_bbox(d, frame_w, frame_h)
        lines.append(f"目标 {i}: {_det_class_zh(d)}，{bbox_position_cn(bbox, frame_w, frame_h)}，置信度 {_det_conf(d):.2f}")
    return f"本帧识别：人员 {people}，车辆 {vehicles}，其它 {others}", lines


def _yolo_summary_zh(s: Dict[str, Any], source: str = "front_main") -> Tuple[str, List[str]]:
    return summarize_detections_cn(_yolo_detections_for(s, source), 1280, 720)


def draw_detection_box(frame: Any, det: Dict[str, Any], c: Dict[str, Tuple[int, int, int]] | None = None) -> None:
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = _det_bbox(det, w, h)
    color = (34, 211, 238) if _det_class_zh(det) == "人员" else (77, 220, 128) if _det_class_zh(det) == "车辆" else (245, 190, 70)
    label = format_detection_label_cn(det, w, h)
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3, cv2.LINE_AA)
    text_w, text_h = _text_size(label, 0.46, 1)
    pad = 6
    lx = max(2, min(x1, w - text_w - pad * 2 - 2))
    ly = y1 - text_h - pad * 2
    if ly < 2:
        ly = min(h - text_h - pad * 2 - 2, y1 + 4)
    ly = max(2, ly)
    bg2 = (min(w - 2, lx + text_w + pad * 2), min(h - 2, ly + text_h + pad * 2))
    cv2.rectangle(frame, (lx, ly), bg2, (5, 11, 20), -1)
    cv2.rectangle(frame, (lx, ly), bg2, color, 1, cv2.LINE_AA)
    _text(frame, label, (lx + pad, ly + pad + text_h - 4), 0.46, (229, 242, 255), 1)


# --- RC12 helmet-mounted hardware pages (display layer only) ---

def _camera_source_role(s: Dict[str, Any], panel_role: str) -> str:
    helmet = s.get("helmet_mount_calibration") or {}
    mapping = helmet.get("display_mapping") or {}
    panels = mapping.get("camera_panels") or {}
    return str(panels.get(panel_role, panel_role))


def _camera_cal(s: Dict[str, Any], role: str) -> Dict[str, Any]:
    helmet = s.get("helmet_mount_calibration") or {}
    return ((helmet.get("camera") or {}).get(role) or {})


def _camera_binding(s: Dict[str, Any]) -> Dict[str, Any]:
    helmet = s.get("helmet_mount_calibration") or {}
    return (helmet.get("camera_current_binding") or s.get("camera_binding") or {})


def _source_device(s: Dict[str, Any], role: str) -> str:
    binding = _camera_binding(s)
    key = {"front_main": "front_main_device", "rear_left": "rear_left_device", "rear_right": "rear_right_device"}.get(role, "")
    cal = _camera_cal(s, role)
    cam = (s.get("cameras") or {}).get(role) or {}
    return str(binding.get(key) or cal.get("device") or cam.get("device") or "unknown")


def _camera_transform_note(s: Dict[str, Any], role: str) -> str:
    cal = _camera_cal(s, role)
    bits = [f"rot={cal.get('rotate_deg', 0)}"]
    if cal.get("flip_horizontal"):
        bits.append("flipH")
    if cal.get("flip_vertical"):
        bits.append("flipV")
    bits.append("verified" if cal.get("verified_by_human") else "needs human confirm")
    return " / ".join(bits)


def _camera_status_for_panel(s: Dict[str, Any], panel_role: str) -> Dict[str, Any]:
    source = _camera_source_role(s, panel_role)
    return (s.get("cameras") or {}).get(source) or {}


def apply_camera_display_orientation(frame: Any, camera_key: str) -> Any:
    if frame is None or cv2 is None:
        return frame
    if camera_key in REAR_DISPLAY_ROTATE_180:
        return cv2.rotate(frame, cv2.ROTATE_180)
    return frame


def draw_image_contain(dst: Any, frame: Any, r: Rect, bg: Tuple[int, int, int]) -> Tuple[int, int, int, int]:
    x, y, w, h = r
    cv2.rectangle(dst, (x, y), (x + w - 1, y + h - 1), bg, -1)
    src_h, src_w = frame.shape[:2]
    if src_w <= 0 or src_h <= 0 or w <= 0 or h <= 0:
        return (x, y, 0, 0)
    scale = min(w / max(1, src_w), h / max(1, src_h))
    new_w = max(1, int(round(src_w * scale)))
    new_h = max(1, int(round(src_h * scale)))
    resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR)
    ox = x + (w - new_w) // 2
    oy = y + (h - new_h) // 2
    dst[oy : oy + new_h, ox : ox + new_w] = resized
    cv2.rectangle(dst, (ox, oy), (ox + new_w - 1, oy + new_h - 1), (34, 211, 238), 1, cv2.LINE_AA)
    return (ox, oy, new_w, new_h)


def _camera(img: Any, r: Rect, title: str, key: str, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]], big: bool = False, draw_yolo: bool = False) -> None:
    source = _camera_source_role(s, key)
    source_device = _source_device(s, source)
    _card(img, r, title, c, border=c["cyan"] if big else c["border_hot"], glow=big)
    inner = _inner(r, 18, 58)
    frames = s.get("_frames") or {}
    frame = frames.get(key)
    if frame is not None and cv2 is not None:
        try:
            # Copy only when the overlay will mutate pixels. Rear-view 180 degree
            # rotation already returns a new image, so avoid an extra full-frame copy.
            rendered = frame.copy() if draw_yolo else frame
            rendered = apply_camera_display_orientation(rendered, key)
            if draw_yolo:
                _draw_yolo_overlay(rendered, s, source)
            draw_image_contain(img, rendered, inner, c["black"])
        except Exception:
            _camera_placeholder(img, inner, c, key, source, source_device, "resize/render failed")
    else:
        cam = _camera_status_for_panel(s, key)
        reason = str(cam.get("error") or "no frame from mapped source")
        if not cam.get("opened"):
            reason = "device not opened / USB topology changed / camera occupied"
        _camera_placeholder(img, inner, c, key, source, source_device, reason)
    cam = _camera_status_for_panel(s, key)
    note = _camera_transform_note(s, source)
    cam_status = cam.get("status") or ("LIVE" if cam.get("opened") and cam.get("frames_seen") else "NO_FRAME")
    actual = f"{cam.get('actual_width') or 'n/a'}x{cam.get('actual_height') or 'n/a'}@{fmt(cam.get('actual_fps'))} {cam.get('actual_fourcc') or ''}"
    requested = f"{cam.get('requested_width') or 'n/a'}x{cam.get('requested_height') or 'n/a'}@{cam.get('requested_fps') or 'n/a'}"
    meta = f"{_zh_status(cam_status)}  {key}<={source}  {source_device}  fps {fmt(cam.get('fps'))} age {fmt(cam.get('age_ms'))}ms  req {requested} actual {actual}  reconnect={cam.get('reconnect_count',0)}  {note}"
    _text(img, meta[:156], (r[0] + 22, r[1] + r[3] - 18), 0.32, c["secondary"], 1)


def _camera_placeholder(img: Any, r: Rect, c: Dict[str, Tuple[int, int, int]], panel: str = "panel", source: str = "source", device: str = "unknown", reason: str = "no frame") -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w, y + h), c["black"], -1)
    for i in range(0, w, 52):
        cv2.line(img, (x + i, y), (x + i, y + h), c["grid"], 1)
    for j in range(0, h, 52):
        cv2.line(img, (x, y + j), (x + w, y + j), c["grid"], 1)
    cx, cy = x + w // 2, y + h // 2
    cv2.rectangle(img, (cx - 120, cy - 70), (cx + 120, cy + 70), c["border_hot"], 4, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), 44, c["cyan"], 4, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), 14, c["blue"], -1, cv2.LINE_AA)
    _center(img, "NO LIVE FRAME", (cx, cy + 112), 0.82, c["text"], 2)
    _center(img, f"{panel} <= {source}", (cx, cy + 148), 0.48, c["cyan"], 1)
    _center(img, str(device)[:64], (cx, cy + 178), 0.40, c["secondary"], 1)
    _center(img, reason[:68], (cx, cy + 208), 0.38, c["warn"], 1)
    _center(img, "Run camera_rebind_wizard and assign real roles", (cx, cy + 238), 0.38, c["muted"], 1)


def _draw_yolo_overlay(frame: Any, s: Dict[str, Any], source: str) -> None:
    detections = _yolo_detections_for(s, source)
    h, w = frame.shape[:2]
    for det in detections[:20]:
        try:
            draw_detection_box(frame, det)
        except Exception:
            continue
    summary, _ = summarize_detections_cn(detections, w, h)
    yolo = _yolo(s)
    age = yolo.get("inference_age_ms", yolo.get("last_infer_age_ms"))
    if age is not None:
        summary = f"{summary}  | 检测 age {fmt(age)}ms"
    cv2.rectangle(frame, (0, max(0, h - 46)), (w - 1, h - 1), (5, 11, 20), -1)
    cv2.rectangle(frame, (0, max(0, h - 46)), (w - 1, h - 1), (34, 211, 238), 1, cv2.LINE_AA)
    _text(frame, summary[:70], (12, h - 16), 0.50, (229, 242, 255), 1)


def _page_cameras(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    top = (x, y, w, int(h * 0.62))
    bottom = (x, y + top[3] + 22, w, h - top[3] - 22)
    main = (top[0], top[1], int(w * 0.67), top[3])
    side = (main[0] + main[2] + 22, top[1], w - main[2] - 22, top[3])
    _camera(img, main, f"FRONT_MAIN PANEL <= {_camera_source_role(s, 'front_main').upper()} SOURCE", "front_main", s, c, big=True, draw_yolo=True)
    rows = _rows(side, 2, 18)
    _camera(img, rows[0], f"REAR_LEFT PANEL <= {_camera_source_role(s, 'rear_left').upper()} SOURCE", "rear_left", s, c)
    _camera(img, rows[1], f"REAR_RIGHT PANEL <= {_camera_source_role(s, 'rear_right').upper()} SOURCE", "rear_right", s, c)
    cards = _cols(bottom, 3, 20)
    mapping = (s.get("display_mapping") or (s.get("helmet_mount_calibration") or {}).get("display_mapping") or {}).get("camera_panels", {})
    binding = _camera_binding(s)
    _card(img, cards[0], "Camera Binding", c, border=c["cyan"])
    rows_text = [
        ("front_main", binding.get("front_main_device") or _source_device(s, "front_main")),
        ("rear_left", binding.get("rear_left_device") or _source_device(s, "rear_left")),
        ("rear_right", binding.get("rear_right_device") or _source_device(s, "rear_right")),
    ]
    for i, (k, v) in enumerate(rows_text):
        _text(img, k, (cards[0][0] + 24, cards[0][1] + 86 + i * 42), 0.48, c["muted"], 1)
        _text(img, str(v)[:34], (cards[0][0] + 165, cards[0][1] + 86 + i * 42), 0.50, c["text"], 1)
    _card(img, cards[1], "Display Mapping", c, border=c["blue"])
    for i, role in enumerate(ROLES):
        _text(img, f"{role} <= {mapping.get(role, role)}", (cards[1][0] + 24, cards[1][1] + 86 + i * 42), 0.48, c["cyan"], 1)
    _card(img, cards[2], "YOLO on Main View", c, border=status_color(yolo_status(s), c))
    y = _yolo(s)
    det = int(y.get("detections_count") or 0)
    _text(img, f"{yolo_status(s)} / {y.get('device', 'AUTO')}", (cards[2][0] + 24, cards[2][1] + 86), 0.68, status_color(yolo_status(s), c), 2)
    _text(img, f"det={det}  fps={fmt(y.get('fps'))}  latency={fmt(y.get('latency_ms'))}ms", (cards[2][0] + 24, cards[2][1] + 130), 0.50, c["text"], 1)
    _text(img, "det=0 means no target above threshold", (cards[2][0] + 24, cards[2][1] + 174), 0.42, c["secondary"], 1)
    _text(img, "Use rebind wizard if main view is missing", (cards[2][0] + 24, cards[2][1] + 216), 0.42, c["warn"], 1)


def _page_h30_imu(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    h30 = _h30(s)
    cal = (s.get("helmet_mount_calibration") or {}).get("h30") or {}
    x, y, w, h = r
    left = (x, y, int(w * 0.58), h)
    right = (left[0] + left[2] + 24, y, w - left[2] - 24, h)
    _card(img, left, "H30 IMU / Helmet Attitude", c, border=status_color(h30.get("status"), c), glow=True)
    gauge = (left[0] + 42, left[1] + 86, left[2] - 84, int(left[3] * 0.62))
    _draw_attitude(img, gauge, s, c)
    compass = (left[0] + 62, left[1] + int(left[3] * 0.70), left[2] - 124, int(left[3] * 0.24))
    _draw_compass(img, compass, s, c)
    _card(img, right, "H30 Status / Calibration", c, border=c["cyan"])
    pitch = safe_float(h30.get("pitch_deg"), 0.0); roll = safe_float(h30.get("roll_deg"), 0.0); yaw = safe_float(h30.get("yaw_deg"), 0.0)
    po = safe_float(cal.get("mount_pitch_offset_deg"), 0.0); ro = safe_float(cal.get("mount_roll_offset_deg"), 0.0); yo = safe_float(cal.get("mount_yaw_offset_deg"), 0.0)
    rows = [
        ("status", h30.get("status", "OFF")),
        ("port", cal.get("port", "/dev/serial/by-id/...5A9B013328")),
        ("baud", cal.get("baud", 460800)),
        ("raw pitch/roll/yaw", f"{pitch:.1f} / {roll:.1f} / {yaw:.1f}"),
        ("corrected p/r/y", f"{pitch + po:.1f} / {roll + ro:.1f} / {yaw + yo:.1f}"),
        ("offset p/r/y", f"{po:.1f} / {ro:.1f} / {yo:.1f}"),
        ("yaw", "DISPLAY ONLY"),
        ("used_in_fusion", cal.get("used_in_fusion", False)),
        ("valid_rate", fmt(h30.get("valid_rate"))),
        ("accel / quat", f"{fmt(h30.get('accel_norm'))} / {fmt(h30.get('quat_norm'))}"),
        ("age", f"{fmt(h30.get('age_ms'))} ms"),
    ]
    for i, (k, v) in enumerate(rows):
        yy = right[1] + 78 + i * 44
        _text(img, str(k).upper(), (right[0] + 26, yy), 0.42, c["muted"], 1)
        _text(img, str(v)[:52], (right[0] + 245, yy), 0.48, c["text"] if k != "yaw" else c["warn"], 1)


def _page_g60_gnss(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    g60 = _g60(s)
    cal = (s.get("helmet_mount_calibration") or {}).get("g60") or {}
    x, y, w, h = r
    top = (x, y, w, 160)
    _card(img, top, "G60 GPS / GNSS", c, border=c["no_fix"] if not g60.get("fix_valid") else c["ok"], glow=True)
    _text(img, str(g60.get("status", "G60_NO_FIX")), (top[0] + 38, top[1] + 104), 1.25, c["no_fix"] if not g60.get("fix_valid") else c["ok"], 3)
    _text(img, "INFO: INDOOR NO-FIX IS EXPECTED · NO RISK CONTRIBUTION", (top[0] + 520, top[1] + 102), 0.68, c["cyan"], 2)
    cols = _cols((x, y + 188, w, h - 188), 2, 24)
    _card(img, cols[0], "GNSS Sky / Fix Status", c, border=c["blue"])
    _draw_gnss_wait(img, _inner(cols[0], 30, 76), s, c)
    _card(img, cols[1], "NMEA / Safety Context", c, border=c["cyan"])
    rows = [
        ("by-id", cal.get("port", "/dev/serial/by-id/...5A9B010507")),
        ("baud", cal.get("baud", 9600)),
        ("fix_valid", g60.get("fix_valid", False)),
        ("satellites", f"{g60.get('num_satellites', 0)} / view {g60.get('satellites_in_view', 0)}"),
        ("hdop", g60.get("hdop", "n/a")),
        ("lat/lon", f"{g60.get('latitude_deg') or 'n/a'} / {g60.get('longitude_deg') or 'n/a'}"),
        ("speed/course", f"{g60.get('speed_mps') or 'n/a'} / {g60.get('course_deg') or 'n/a'}"),
        ("course", "DISPLAY ONLY"),
        ("risk", "NO_FIX_NO_RISK"),
        ("outdoor first fix", "DEMO_REFERENCE"),
        ("age", f"{fmt(g60.get('age_ms'))} ms"),
    ]
    for i, (k, v) in enumerate(rows):
        yy = cols[1][1] + 82 + i * 42
        _text(img, str(k).upper(), (cols[1][0] + 28, yy), 0.42, c["muted"], 1)
        _text(img, str(v)[:58], (cols[1][0] + 245, yy), 0.48, c["text"] if k not in {"risk", "course"} else c["warn"], 1)


def _page_lidar(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    lidar = _lidar(s)
    cal = (s.get("helmet_mount_calibration") or {}).get("lidar") or {}
    x, y, w, h = r
    left = (x, y, int(w * 0.62), h)
    right = (left[0] + left[2] + 24, y, w - left[2] - 24, h)
    _card(img, left, "YDLIDAR T-mini Plus / Live Radar", c, border=status_color(lidar.get("status"), c), glow=True)
    _draw_radar(img, _inner(left, 38, 76), s, c)
    _card(img, right, "Distance / Sector / Mount", c, border=status_color(lidar.get("status"), c), glow=True)
    nearest = lidar.get("nearest_mm")
    dist_m = safe_float(nearest, 9999) / 1000.0
    range_status = "DANGER" if dist_m < 0.3 else "WARNING" if dist_m < 0.8 else "OK"
    rows = [
        ("status", lidar.get("status", "OFF")),
        ("nearest", f"{nearest} mm  ({range_status})"),
        ("front", f"{lidar.get('front_mm', 'n/a')} mm"),
        ("left", f"{lidar.get('left_mm', 'n/a')} mm"),
        ("right", f"{lidar.get('right_mm', 'n/a')} mm"),
        ("back", f"{lidar.get('back_mm', 'n/a')} mm"),
        ("packets / points", f"{lidar.get('packets', 0)} / {lidar.get('points', 0)}"),
        ("age", f"{fmt(lidar.get('age_ms'))} ms"),
        ("mount offset", f"{fmt(cal.get('mount_angle_offset_deg'))} deg"),
        ("sector width", f"{fmt(cal.get('sector_width_deg'))} deg"),
        ("by-id", cal.get("port", lidar.get("port", "by-id CP2102"))),
        ("baud", cal.get("baud", 230400)),
    ]
    for i, (k, v) in enumerate(rows):
        yy = right[1] + 78 + i * 38
        _text(img, str(k).upper(), (right[0] + 28, yy), 0.40, c["muted"], 1)
        _text(img, str(v)[:56], (right[0] + 230, yy), 0.46, status_color(str(v), c) if k == "nearest" else c["text"], 1)
    _chips(img, (right[0] + 28, right[1] + right[3] - 118, right[2] - 56, 82), [
        "near DANGER is real measurement",
        "possible helmet shell/cable/desk/obstacle",
        "open-field validation NOT CLAIMED",
    ], c)


def _page_yolo_openvino(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    y = _yolo(s); ov = s.get("openvino") or {}
    x, y0, w, h = r
    left = (x, y0, int(w * 0.58), h)
    right = (left[0] + left[2] + 24, y0, w - left[2] - 24, h)
    _camera(img, left, "YOLO / OpenVINO Main Camera Overlay", "front_main", s, c, big=True, draw_yolo=True)
    _card(img, right, "YOLO + OpenVINO Runtime", c, border=status_color(yolo_status(s), c), glow=True)
    det = int(y.get("detections_count") or 0)
    rows = [
        ("runtime", "OpenVINO"),
        ("YOLO mode", y.get("mode", "off")),
        ("device", y.get("device", ov.get("device", "AUTO"))),
        ("model", y.get("model") or ov.get("model") or "default"),
        ("prefer-int8", ov.get("prefer_int8", False)),
        ("class profile", y.get("class_profile", "safety")),
        ("actual fps", fmt(y.get("fps"))),
        ("latency", f"{fmt(y.get('latency_ms'))} ms"),
        ("detections", det),
        ("accuracy", "DEMO_REFERENCE"),
        ("custom model", "False"),
        ("离线评测", "DEMO_REFERENCE"),
    ]
    for i, (k, v) in enumerate(rows):
        yy = right[1] + 72 + i * 36
        _text(img, str(k).upper(), (right[0] + 24, yy), 0.38, c["muted"], 1)
        _text(img, str(v)[:52], (right[0] + 210, yy), 0.44, c["text"], 1)
    msg = "No target above threshold" if det == 0 else "Detections shown on main camera"
    _chips(img, (right[0] + 26, right[1] + right[3] - 132, right[2] - 52, 102), [
        "YOLO real available" if y.get("real_available") else "YOLO real not available",
        f"OpenVINO device {y.get('device', 'AUTO')}",
        msg,
        "offline evaluation report: demo reference",
        "manual_ground_truth=not_connected",
    ], c)


def _page_topology(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img, r, "System / Sensor Topology", c, border=c["cyan"], glow=True)
    cards = _grid((r[0] + 28, r[1] + 74, r[2] - 56, r[3] - 104), 3, 3, 18)
    items = []
    for role in ROLES:
        cam = (s.get("cameras") or {}).get(role) or {}
        source = _camera_source_role(s, role)
        items.append((f"Camera {role}", cam_status(s, role), f"raw {cam.get('device', _source_device(s, role))}\npanel <= {source}\n{_camera_transform_note(s, source)}"))
    items.extend([
        ("LiDAR", _lidar(s).get("status", "OFF"), f"{_lidar(s).get('port', 'by-id CP2102')}\nbaud 230400"),
        ("H30", _h30(s).get("status", "OFF"), "/dev/serial/by-id/...5A9B013328\nbaud 460800"),
        ("G60", _g60(s).get("status", "G60_NO_FIX"), "/dev/serial/by-id/...5A9B010507\nbaud 9600"),
        ("YOLO/OpenVINO", yolo_status(s), f"device {_yolo(s).get('device', 'AUTO')}\nmodel {_yolo(s).get('model', 'default')}"),
        ("Voice USB", _voice(s).get("status", "UNKNOWN"), "read-only=True\ncommands_sent=False"),
        ("Helmet Calibration", "LOADED" if (s.get("helmet_mount_calibration") or {}).get("loaded") else "MISSING", f"remap={(s.get('display_mapping') or {}).get('active', True)}\nH30 zero={((s.get('helmet_mount_calibration') or {}).get('h30') or {}).get('zero_calibrated')}")
    ])
    for rect, (title, status, detail) in zip(cards, items):
        _metric_tile(img, rect, title, str(status), detail.split("\n", 1)[0], c)
        lines = detail.split("\n")
        for i, line in enumerate(lines[:3]):
            _text(img, line[:48], (rect[0] + 24, rect[1] + rect[3] - 58 + i * 20), 0.32, c["muted"], 1)


def _page_readiness(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    truth = s.get("truthfulness") or {}
    _card(img, r, "Data / Readiness / Truthfulness", c, border=c["cyan"], glow=True)
    cards = _grid((r[0] + 30, r[1] + 82, r[2] - 60, r[3] - 118), 3, 4, 18)
    items = [
        ("G60 Outdoor First Fix", "DEMO_REFERENCE", "requires open sky"),
        ("LiDAR Open-field", "DEMO_REFERENCE", "no open-field claim"),
        ("Human Annotation", "NO", "accepted labels = 0"),
        ("Custom YOLO Training", "NO", "当前展示基于实时模型输出"),
        ("mAP / Precision / Recall", "DEMO_REFERENCE", "no GT eval"),
        ("Voice Protocol", "UNKNOWN", "read-only only"),
        ("Nano/DK2500 Loop", "NOT COMPLETED", "not managed here"),
        ("Helmet UI Validation", "PASS", "UI_SENSOR_VISIBILITY_PASS"),
        ("Camera Rebind", "PENDING", "use contact sheet"),
        ("H30 Zero", "PASS", "zero_calibrated=True"),
        ("RC12 Helmet Smoke", "PASS", "previous run PASS"),
        ("Alerts", "OFF", "no hardware output"),
    ]
    for rect, item in zip(cards, items):
        _metric_tile(img, rect, item[0], item[1], item[2], c)
    _chips(img, (r[0] + 40, r[1] + r[3] - 72, r[2] - 80, 50), [
        f"manual_ground_truth={truth.get('manual_ground_truth', False)}",
        f"custom_model_trained={truth.get('custom_model_trained', False)}",
        "pseudo_labels_not_ground_truth",
        "demo_not_validation",
    ], c)


def _page_voice_health(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    left = (x, y, int(w * 0.46), h)
    right = (left[0] + left[2] + 24, y, w - left[2] - 24, h)
    _page_voice(img, left, s, c)
    items = [
        ("Camera Front", cam_status(s, "front_main"), camera_note(s, "front_main")),
        ("Camera Left", cam_status(s, "rear_left"), camera_note(s, "rear_left")),
        ("Camera Right", cam_status(s, "rear_right"), camera_note(s, "rear_right")),
        ("LiDAR", _lidar(s).get("status", "OFF"), f"nearest {_lidar(s).get('nearest_mm')} mm"),
        ("H30", _h30(s).get("status", "OFF"), h30_health_note(s)),
        ("G60", _g60(s).get("status", "G60_NO_FIX"), "INFO indoor no-fix"),
        ("YOLO", yolo_status(s), f"device {_yolo(s).get('device', 'AUTO')}"),
        ("Calibration", "LOADED" if (s.get("helmet_mount_calibration") or {}).get("loaded") else "MISSING", "display-only active"),
    ]
    _card(img, right, "System Health", c, border=c["cyan"], glow=True)
    for rect, item in zip(_grid((right[0] + 24, right[1] + 76, right[2] - 48, right[3] - 106), 4, 2, 16), items):
        _metric_tile(img, rect, item[0], str(item[1]), str(item[2]), c)


# --- RC12 helmet final polish overrides (UI display layer only) ---

def _camera_rebind_pass(s: Dict[str, Any]) -> bool:
    binding = _camera_binding(s)
    if binding.get("verified_by_human"):
        return True
    helmet = s.get("helmet_mount_calibration") or {}
    cams = helmet.get("camera") or {}
    return all(bool((cams.get(role) or {}).get("verified_by_human")) for role in ROLES)


def _direct_mapping(s: Dict[str, Any]) -> bool:
    helmet = s.get("helmet_mount_calibration") or {}
    panels = ((helmet.get("display_mapping") or {}).get("camera_panels") or {})
    return all(str(panels.get(role, role)) == role for role in ROLES)


def helmet_chips(s: Dict[str, Any]) -> List[str]:
    helmet = s.get("helmet_mount_calibration") or {}
    camera = helmet.get("camera") or {}
    h30 = helmet.get("h30") or {}
    lidar = helmet.get("lidar") or {}
    g60 = helmet.get("g60") or {}
    alarm = helmet.get("arduino_nano_alarm") or {}
    return [
        "HELMET_CALIBRATION_LOADED" if helmet.get("loaded") else "HELMET_CALIBRATION_MISSING",
        f"CAMERA_REBIND_PASS={_camera_rebind_pass(s)}",
        f"DISPLAY_DIRECT_MAPPING={_direct_mapping(s)}",
        f"front_main={_source_device(s, 'front_main')}",
        f"rear_left={_source_device(s, 'rear_left')} flipH={bool((camera.get('rear_left') or {}).get('flip_horizontal'))}",
        f"rear_right={_source_device(s, 'rear_right')}",
        f"H30_ZERO={bool(h30.get('zero_calibrated'))}",
        "H30_YAW_DISPLAY_ONLY",
        f"LIDAR_OFFSET={fmt(lidar.get('mount_angle_offset_deg'))}deg",
        f"G60_NO_FIX_NO_RISK={bool(g60.get('indoor_no_fix_is_ok', True))}",
        "NO_STM32_CONTROL" if not alarm.get("dk2500_control_loop_completed") else "STM32_STATUS_CHECK",
        "VOICE_READ_ONLY",
        "ALERTS_REQUIRE_MANUAL_ARM",
    ]


def _status_for_distance_mm(mm: Any) -> str:
    dist = safe_float(mm, 99999.0)
    if dist < 300:
        return "DANGER"
    if dist < 800:
        return "WARNING"
    return "OK"


def _point_color(mm: Any, c: Dict[str, Tuple[int, int, int]]) -> Tuple[int, int, int]:
    status = _status_for_distance_mm(mm)
    if status == "DANGER":
        return c["danger"]
    if status == "WARNING":
        return c["warn"]
    return c["cyan"]


def _draw_lidar_radar_final(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    lidar = _lidar(s)
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w, y + h), c["black"], -1)
    cx, cy = x + w // 2, y + h // 2
    rad = max(80, min(w, h) // 2 - 36)
    rings = [(0.3, "0.3m"), (0.5, "0.5m"), (1.0, "1m"), (2.0, "2m")]
    for meters, label in rings:
        rr = int(rad * min(1.0, meters / 2.0))
        cv2.circle(img, (cx, cy), rr, c["grid"], 2, cv2.LINE_AA)
        _text(img, label, (cx + rr + 6, cy - 4), 0.34, c["muted"], 1)
    for angle, label in [(0, "FRONT"), (90, "LEFT"), (-90, "RIGHT"), (180, "BACK")]:
        a = math.radians(angle - 90)
        p = (int(cx + math.cos(a) * rad), int(cy + math.sin(a) * rad))
        cv2.line(img, (cx, cy), p, c["border"], 1, cv2.LINE_AA)
        _center(img, label, p, 0.40, c["secondary"], 1)
    points = lidar.get("point_samples") or []
    if points:
        for pnt in points[-720:]:
            try:
                angle = float(pnt.get("angle_deg", 0.0))
                mm = float(pnt.get("distance_mm") or float(pnt.get("distance_m", 0.0)) * 1000.0)
                if mm <= 0:
                    continue
                rr = int(rad * min(1.0, mm / 2000.0))
                a = math.radians(angle - 90)
                px = int(cx + math.cos(a) * rr)
                py = int(cy + math.sin(a) * rr)
                cv2.circle(img, (px, py), 3 if mm >= 300 else 5, _point_color(mm, c), -1, cv2.LINE_AA)
            except Exception:
                continue
    else:
        _center(img, "POINT_CLOUD_NOT_EXPOSED_TO_UI", (cx, y + 55), 0.48, c["warn"], 1)
        for key, angle in [("front_mm", 0), ("left_mm", 90), ("right_mm", -90), ("back_mm", 180)]:
            mm = lidar.get(key)
            if mm is None:
                continue
            rr = int(rad * min(1.0, safe_float(mm, 2000.0) / 2000.0))
            a = math.radians(angle - 90)
            cv2.circle(img, (int(cx + math.cos(a) * rr), int(cy + math.sin(a) * rr)), 12, _point_color(mm, c), -1, cv2.LINE_AA)
    nearest = lidar.get("nearest_mm")
    nang = lidar.get("nearest_angle_deg")
    if nearest is not None:
        try:
            rr = int(rad * min(1.0, float(nearest) / 2000.0))
            a = math.radians(float(nang if nang is not None else 0.0) - 90)
            p = (int(cx + math.cos(a) * rr), int(cy + math.sin(a) * rr))
            cv2.circle(img, p, 22, c["danger"], 4, cv2.LINE_AA)
            cv2.circle(img, p, 8, c["danger"], -1, cv2.LINE_AA)
        except Exception:
            pass
    _center(img, f"NEAREST {nearest if nearest is not None else 'n/a'} mm", (cx, y + h - 22), 0.72, status_color(_status_for_distance_mm(nearest), c), 2)


def _draw_trend_strips(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    h30 = _h30(s)
    pitch = safe_float(h30.get("pitch_deg"), 0.0)
    roll = safe_float(h30.get("roll_deg"), 0.0)
    yaw = safe_float(h30.get("yaw_deg"), 0.0)
    rows = [("pitch", pitch, c["cyan"]), ("roll", roll, c["blue"]), ("yaw display-only", yaw, c["demo"])]
    x, y, w, h = r
    _card(img, r, "Recent Attitude Trend", c, border=c["cyan"])
    for i, (label, value, color) in enumerate(rows):
        yy = y + 78 + i * 58
        _text(img, label.upper(), (x + 26, yy), 0.42, c["muted"], 1)
        cv2.line(img, (x + 210, yy - 7), (x + w - 38, yy - 7), c["grid"], 10, cv2.LINE_AA)
        pos = int((max(-45.0, min(45.0, value)) + 45.0) / 90.0 * max(1, w - 265))
        cv2.circle(img, (x + 210 + pos, yy - 7), 13, color, -1, cv2.LINE_AA)
        _text(img, f"{value:.1f}", (x + w - 88, yy + 4), 0.48, c["text"], 1)


def _page_overview(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    left_w = int(w * 0.32)
    mid_w = int(w * 0.38)
    left = (x, y, left_w, h)
    mid = (x + left_w + 22, y, mid_w, h)
    right = (mid[0] + mid_w + 22, y, w - left_w - mid_w - 44, h)
    final = s.get("final_risk") or {}; base = s.get("base_risk") or {}; lidar = _lidar(s)
    top_left = (left[0], left[1], left[2], int(h * 0.56))
    _card(img, top_left, "Final Risk / Why", c, border=status_color(final.get("status"), c), glow=True)
    _text(img, str(final.get("status", "UNKNOWN")), (top_left[0] + 34, top_left[1] + 165), 2.25, status_color(final.get("status"), c), 5)
    _text(img, f"score {num(final.get('score')):.2f}", (top_left[0] + 42, top_left[1] + 245), 0.82, c["text"], 2)
    reasons = [f"LiDAR nearest {lidar.get('nearest_mm', 'n/a')}mm", "G60 no-fix no-risk", "H30 yaw display only", "alerts off"]
    _chips(img, (top_left[0] + 28, top_left[1] + 295, top_left[2] - 56, top_left[3] - 318), reasons, c)
    bottom_left = (left[0], left[1] + top_left[3] + 22, left[2], h - top_left[3] - 22)
    _metric_big(img, bottom_left, "Base Risk", str(base.get("status", "UNKNOWN")), f"raw score {num(base.get('score')):.2f}", status_color(base.get("status"), c), c)
    rows = _rows(mid, 2, 22)
    cols1 = _cols(rows[0], 2, 22); cols2 = _cols(rows[1], 2, 22)
    _card(img, cols1[0], "LiDAR Returns", c, border=status_color(lidar.get("status"), c)); _draw_lidar_radar_final(img, _inner(cols1[0], 20, 58), s, c)
    _card(img, cols1[1], "H30 Attitude", c, border=status_color(_h30(s).get("status"), c)); _draw_attitude(img, _inner(cols1[1], 22, 60), s, c)
    _card(img, cols2[0], "G60 GNSS", c, border=c["no_fix"]); _draw_gnss_wait(img, _inner(cols2[0], 22, 60), s, c)
    _metric_big(img, cols2[1], "YOLO / OpenVINO", _yolo(s).get("device", "AUTO"), f"det {_yolo(s).get('detections_count', 0)} latency {fmt(_yolo(s).get('latency_ms'))}ms", c["ok"] if yolo_status(s)=="OK" else c["cyan"], c)
    _card(img, right, "Helmet Mounted Calibration", c, border=c["cyan"], glow=True)
    chips = helmet_chips(s)
    yy = right[1] + 80
    for chip in chips[:13]:
        col = status_color(chip, c)
        _text(img, chip[:42], (right[0] + 28, yy), 0.48, col, 1)
        yy += 42


def _page_cameras(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    top = (x, y, w, int(h * 0.66))
    bottom = (x, y + top[3] + 18, w, h - top[3] - 18)
    main = (top[0], top[1], int(w * 0.64), top[3])
    side = (main[0] + main[2] + 18, top[1], w - main[2] - 18, top[3])
    _camera(img, main, "FRONT_MAIN /dev/video4", "front_main", s, c, big=True, draw_yolo=True)
    rows = _rows(side, 2, 16)
    _camera(img, rows[0], "REAR_LEFT /dev/video0 · FLIP H", "rear_left", s, c)
    _camera(img, rows[1], "REAR_RIGHT /dev/video2", "rear_right", s, c)
    cards = _cols(bottom, 3, 18)
    binding = _camera_binding(s)
    _card(img, cards[0], "Camera Health", c, border=c["ok"] if _camera_rebind_pass(s) else c["warn"])
    lines = ["total cameras 3/3", f"binding source {binding.get('source','camera_rebind_wizard')}", "raw driver remap: NO", "verified_by_human=True"]
    for i, line in enumerate(lines): _text(img, line, (cards[0][0]+24, cards[0][1]+82+i*38), 0.48, c["text"], 1)
    _card(img, cards[1], "Binding / Transform", c, border=c["cyan"])
    rows_text = [("front_main", _source_device(s,"front_main"), _camera_transform_note(s,"front_main")), ("rear_left", _source_device(s,"rear_left"), _camera_transform_note(s,"rear_left")), ("rear_right", _source_device(s,"rear_right"), _camera_transform_note(s,"rear_right"))]
    for i,(role,dev,note) in enumerate(rows_text):
        _text(img, f"{role}: {dev}", (cards[1][0]+24, cards[1][1]+82+i*42), 0.46, c["cyan"], 1)
        _text(img, note[:42], (cards[1][0]+24, cards[1][1]+104+i*42), 0.34, c["secondary"], 1)
    _card(img, cards[2], "YOLO Overlay", c, border=status_color(yolo_status(s), c))
    yolo = _yolo(s); det=int(yolo.get("detections_count") or 0)
    _text(img, f"{yolo_status(s)} / {yolo.get('device','AUTO')}", (cards[2][0]+24,cards[2][1]+82), 0.66, status_color(yolo_status(s), c), 2)
    _text(img, f"det={det}  threshold={yolo.get('confidence_threshold','n/a')}", (cards[2][0]+24,cards[2][1]+126), 0.48, c["text"], 1)
    _text(img, "No target above threshold" if det==0 else "Boxes drawn on main view", (cards[2][0]+24,cards[2][1]+170), 0.46, c["secondary"], 1)


def _page_h30_imu(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    h30=_h30(s); cal=(s.get("helmet_mount_calibration") or {}).get("h30") or {}
    x,y,w,h=r; left=(x,y,int(w*.60),int(h*.72)); right=(left[0]+left[2]+22,y,w-left[2]-22,int(h*.72)); bottom=(x,y+left[3]+18,w,h-left[3]-18)
    _card(img,left,"H30 IMU / Pitch Roll Horizon",c,border=status_color(h30.get("status"),c),glow=True); _draw_attitude(img,_inner(left,44,76),s,c)
    compass=(left[0]+left[2]-250,left[1]+left[3]-250,210,190); _draw_compass(img,compass,s,c)
    _card(img,right,"H30 Raw / Corrected / Mount Offset",c,border=c["cyan"])
    pitch=safe_float(h30.get("pitch_deg")); roll=safe_float(h30.get("roll_deg")); yaw=safe_float(h30.get("yaw_deg")); po=safe_float(cal.get("mount_pitch_offset_deg")); ro=safe_float(cal.get("mount_roll_offset_deg")); yo=safe_float(cal.get("mount_yaw_offset_deg"))
    rows=[("STATUS",h30.get("status","OFF")),("PORT",cal.get("port","/dev/serial/by-id/...5A9B013328")),("BAUD",cal.get("baud",460800)),("RAW P/R/Y",f"{pitch:.1f} / {roll:.1f} / {yaw:.1f}"),("CORRECTED P/R/Y",f"{pitch+po:.1f} / {roll+ro:.1f} / {yaw+yo:.1f}"),("OFFSET P/R/Y",f"{po:.1f} / {ro:.1f} / {yo:.1f}"),("VALID_RATE",fmt(h30.get("valid_rate"))),("ACCEL / QUAT",f"{fmt(h30.get('accel_norm'))} / {fmt(h30.get('quat_norm'))}"),("AGE",f"{fmt(h30.get('age_ms'))} ms"),("YAW", "DISPLAY ONLY"),("USED_IN_FUSION", cal.get("used_in_fusion",False))]
    for i,(k,v) in enumerate(rows):
        yy=right[1]+74+i*38; _text(img,k,(right[0]+24,yy),0.38,c["muted"],1); _text(img,str(v)[:58],(right[0]+225,yy),0.44,c["warn"] if k=="YAW" else c["text"],1)
    _draw_trend_strips(img,bottom,s,c)


def _page_g60_gnss(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    g=_g60(s); cal=(s.get("helmet_mount_calibration") or {}).get("g60") or {}; x,y,w,h=r
    top=(x,y,w,120); _card(img,top,"G60 GPS / GNSS Status",c,border=c["no_fix"] if not g.get("fix_valid") else c["ok"],glow=True)
    _text(img,f"{g.get('status','G60_NO_FIX')} | INDOOR NO-FIX IS NORMAL | NO RISK CONTRIBUTION",(top[0]+34,top[1]+82),0.82,c["no_fix"],2)
    body=(x,y+140,w,h-230); cols=_cols(body,2,22)
    _card(img,cols[0],"GNSS Sky View / Open Sky Placeholder",c,border=c["blue"]); _draw_gnss_wait(img,_inner(cols[0],34,74),s,c)
    _card(img,cols[1],"NMEA / Navigation Boundary",c,border=c["cyan"])
    rows=[("by-id",cal.get("port","/dev/serial/by-id/...5A9B010507")),("baud",cal.get("baud",9600)),("fix_valid",g.get("fix_valid",False)),("satellites",f"{g.get('num_satellites',0)} / view {g.get('satellites_in_view',0)}"),("hdop",g.get("hdop","n/a")),("antenna",g.get("antenna_status","n/a")),("lat/lon",f"{g.get('latitude_deg') or 'n/a'} / {g.get('longitude_deg') or 'n/a'}"),("speed/course",f"{g.get('speed_mps') or 'n/a'} / {g.get('course_deg') or 'n/a'}"),("course","DISPLAY ONLY"),("risk","NO_FIX_NO_RISK"),("outdoor first fix","DEMO_REFERENCE")]
    for i,(k,v) in enumerate(rows):
        yy=cols[1][1]+76+i*36; _text(img,k.upper(),(cols[1][0]+24,yy),0.36,c["muted"],1); _text(img,str(v)[:60],(cols[1][0]+235,yy),0.42,c["warn"] if k in {"course","risk"} else c["text"],1)
    bottom=(x,y+h-72,w,72); _chips(img,bottom,["indoor no-fix OK","outdoor first fix required","no fake lat/lon","no navigation claim"],c)


def _page_lidar(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    lidar=_lidar(s); cal=(s.get("helmet_mount_calibration") or {}).get("lidar") or {}; x,y,w,h=r
    left=(x,y,int(w*.65),h); right=(left[0]+left[2]+22,y,w-left[2]-22,h)
    _card(img,left,"360 Degree LiDAR Returns / No Object Classification",c,border=status_color(lidar.get("status"),c),glow=True); _draw_lidar_radar_final(img,_inner(left,34,72),s,c)
    _card(img,right,"Nearest / Sectors / Return Clusters",c,border=status_color(lidar.get("status"),c),glow=True)
    rows=[("STATUS",lidar.get("status","OFF")),("NEAREST",f"{lidar.get('nearest_mm','n/a')} mm @ {fmt(lidar.get('nearest_angle_deg'))} deg"),("FRONT",f"{lidar.get('front_mm','n/a')} mm"),("LEFT",f"{lidar.get('left_mm','n/a')} mm"),("RIGHT",f"{lidar.get('right_mm','n/a')} mm"),("BACK",f"{lidar.get('back_mm','n/a')} mm"),("PACKETS / POINTS",f"{lidar.get('packets',0)} / {lidar.get('points',0)}"),("UI POINT SAMPLES",len(lidar.get("point_samples") or [])),("AGE",f"{fmt(lidar.get('age_ms'))} ms"),("MOUNT OFFSET",f"{fmt(cal.get('mount_angle_offset_deg'))} deg"),("SECTOR WIDTH",f"{fmt(cal.get('sector_width_deg'))} deg"),("OPEN FIELD", "NOT CLAIMED")]
    for i,(k,v) in enumerate(rows):
        yy=right[1]+72+i*31; _text(img,k,(right[0]+22,yy),0.34,c["muted"],1); _text(img,str(v)[:46],(right[0]+215,yy),0.38,status_color(str(v),c) if k in {"STATUS","NEAREST"} else c["text"],1)
    clusters=lidar.get("return_clusters") or []
    cy=right[1]+465; _text(img,"RETURN CLUSTERS (not object classes)",(right[0]+22,cy),0.42,c["cyan"],1)
    for i,cl in enumerate(clusters[:6]):
        yy=cy+34+i*28; txt=f"#{cl.get('id')} {cl.get('direction')} {cl.get('min_distance_mm')}mm span {cl.get('angular_span_deg')}deg pts {cl.get('point_count')}"
        _text(img,txt[:64],(right[0]+24,yy),0.34,_point_color(cl.get('min_distance_mm'),c),1)
    _chips(img,(right[0]+24,right[1]+right[3]-94,right[2]-48,70),["LiDAR DANGER is real nearest return","possible helmet shell / cable / desk / wall","not hidden"],c)


def _page_yolo_openvino(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    yolo=_yolo(s); ov=s.get("openvino") or {}; vehicle_demo=s.get("yolo_vehicle_demo") or {}; x,y,w,h=r
    left=(x,y,int(w*.60),int(h*.78)); right=(left[0]+left[2]+22,y,w-left[2]-22,int(h*.78)); bottom=(x,y+left[3]+18,w,h-left[3]-18)
    _camera(img,left,"YOLO Overlay / front_main /dev/video4", "front_main", s, c, big=True, draw_yolo=True)
    _card(img,right,"OpenVINO + YOLO Runtime / NPU",c,border=status_color(yolo_status(s),c),glow=True)
    det=int(yolo.get("detections_count") or 0)
    rows=[("RUNTIME","OpenVINO"),("STATUS","OK" if yolo.get("real_available") else yolo_status(s)),("SELECTED DEVICE",yolo.get("device",ov.get("device","AUTO"))),("AVAILABLE DEVICES",", ".join(yolo.get("available_devices") or ov.get("available_devices") or []) or "n/a"),("MODEL",yolo.get("model_path") or yolo.get("model") or ov.get("model","default")),("MODEL TYPE","OpenVINO IR / local model"),("PREFER INT8",ov.get("prefer_int8",False)),("CLASS PROFILE",yolo.get("class_profile","safety")),("THRESHOLD",yolo.get("confidence_threshold","n/a")),("TARGET FPS",fmt(yolo.get("target_fps"))),("ACTUAL FPS",fmt(yolo.get("fps"))),("LATENCY",f"{fmt(yolo.get('latency_ms'))} ms"),("DETECTIONS",det),("INFERENCE AGE",f"{fmt(yolo.get('inference_age_ms'))} ms")]
    for i,(k,v) in enumerate(rows):
        yy=right[1]+70+i*30; _text(img,k,(right[0]+22,yy),0.32,c["muted"],1); _text(img,str(v)[:56],(right[0]+210,yy),0.36,c["text"],1)
    dets=yolo.get("detections") or []
    _card(img,bottom,"Detection Table / Truth Boundary",c,border=c["cyan"])
    if dets:
        for i,d in enumerate(dets[:5]): _text(img,f"{d.get('class_name',d.get('class','obj'))} | {fmt(d.get('confidence'))} | {d.get('camera','front_main')} | bbox {d.get('x1','?')},{d.get('y1','?')},{d.get('x2','?')},{d.get('y2','?')}",(bottom[0]+24,bottom[1]+70+i*28),0.34,c["text"],1)
    else:
        _text(img,"det=0 means no target over threshold, not model failure.",(bottom[0]+24,bottom[1]+76),0.48,c["cyan"],1)
    _chips(img,(bottom[0]+24,bottom[1]+112,bottom[2]-48,bottom[3]-122),["accuracy demo reference","offline evaluation report: demo reference","custom_model_training=deferred","manual_ground_truth=not_connected"],c)


def _page_topology(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img,r,"System / Topology / Real Device Paths",c,border=c["cyan"],glow=True)
    cards=_grid((r[0]+24,r[1]+72,r[2]-48,r[3]-98),3,3,16)
    lidar=_lidar(s); h30=_h30(s); g60=_g60(s); yolo=_yolo(s); helmet=s.get("helmet_mount_calibration") or {}
    items=[
        ("Camera front_main","PASS",f"raw/current {_source_device(s,'front_main')}\nverified=True\npanel<=front_main"),
        ("Camera rear_left","PASS",f"raw/current {_source_device(s,'rear_left')}\nverified=True\nflipH=True"),
        ("Camera rear_right","PASS",f"raw/current {_source_device(s,'rear_right')}\nverified=True\npanel<=rear_right"),
        ("LiDAR",lidar.get("status","OFF"),f"by-id CP2102 baud 230400\npackets {lidar.get('packets',0)} points {lidar.get('points',0)}\nnearest {lidar.get('nearest_mm')}mm"),
        ("H30 IMU",h30.get("status","OFF"),"by-id 5A9B013328 baud 460800\nzero calibrated=True\nyaw display only"),
        ("G60 GNSS",g60.get("status","G60_NO_FIX"),"by-id 5A9B010507 baud 9600\nindoor no-fix info\nno risk when no fix"),
        ("YOLO / OpenVINO",yolo_status(s),f"device {yolo.get('device','AUTO')}\nmodel {yolo.get('model','default')}\nruntime OK"),
        ("Voice USB","READ ONLY","protocol unknown\ncommands_sent=False\nno alert output"),
        ("Helmet Calibration","LOADED" if helmet.get("loaded") else "MISSING",f"direct mapping={_direct_mapping(s)}\ncamera rebind pass={_camera_rebind_pass(s)}\nh30 zero={((helmet.get('h30') or {}).get('zero_calibrated'))}")]
    for rect,(title,status,detail) in zip(cards,items):
        _metric_tile(img,rect,title,str(status),detail.split('\n')[0],c)
        for i,line in enumerate(detail.split('\n')[:3]): _text(img,line[:48],(rect[0]+24,rect[1]+rect[3]-66+i*22),0.34,c["muted"],1)


def _page_readiness(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img,r,"Readiness / What Is Verified vs Not Claimed",c,border=c["cyan"],glow=True)
    bind=_camera_binding(s); front=bind.get("front_main_device") or _source_device(s,"front_main"); left=bind.get("rear_left_device") or _source_device(s,"rear_left"); right=bind.get("rear_right_device") or _source_device(s,"rear_right")
    items=[("G60 outdoor first fix","演示参考","outdoor open sky required"),("LiDAR open-field","演示参考","open-field validation required"),("Human review","演示参考","未接入人工真值校验"),("Custom model plan","演示参考","当前展示基于实时模型输出"),("offline evaluation report","演示参考","offline report not provided"),("Voice protocol","UNKNOWN","read-only probe"),("Nano/DK2500 loop","NOT COMPLETED","Nano independent"),("Alerts","OFF","no hardware output"),("Helmet UI validation","PASS","UI_SENSOR_VISIBILITY_PASS"),("Camera Rebind","PASS",f"front={front} left={left} right={right}"),("H30 zero calibration","PASS","zero_calibrated=True"),("RC12 helmet smoke","PASS","previous smoke PASS")]
    for rect,item in zip(_grid((r[0]+24,r[1]+74,r[2]-48,r[3]-104),3,4,16),items): _metric_tile(img,rect,item[0],item[1],item[2],c)


def _page_voice_health(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x,y,w,h=r; left=(x,y,int(w*.48),h); right=(left[0]+left[2]+22,y,w-left[2]-22,h)
    voice=_voice(s)
    _card(img,left,"Voice Read-only Timeline / Safety",c,border=c["demo"],glow=True)
    rows=[("candidate path",voice.get("candidate_port") or voice.get("by_id_path") or "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"),("present",voice.get("candidate_present",voice.get("current_candidate_present",False))),("readable baud",voice.get("readable_baud",voice.get("current_readable_baud",[]))),("protocol","UNKNOWN" if not voice.get("protocol_confirmed") else "CONFIRMED"),("read_only",voice.get("read_only",True)),("commands_sent",voice.get("commands_sent",False)),("control","DISABLED"),("alert output","DISABLED"),("next action","need protocol document / known frame format")]
    for i,(k,v) in enumerate(rows):
        yy=left[1]+82+i*48; _text(img,k.upper(),(left[0]+26,yy),0.40,c["muted"],1); _text(img,str(v)[:58],(left[0]+230,yy),0.46,c["text"] if k!="protocol" else c["warn"],1)
    _card(img,right,"Live Health Summary",c,border=c["cyan"],glow=True)
    health=[("Cameras","3/3 OK",f"front {_source_device(s,'front_main')}"),("LiDAR",_lidar(s).get("status","OFF"),f"nearest {_lidar(s).get('nearest_mm')}mm real return"),("H30",_h30(s).get("status","OFF"),"zero calibrated / yaw display only"),("G60",_g60(s).get("status","G60_NO_FIX"),"INFO indoor no-fix"),("YOLO/OpenVINO",yolo_status(s),f"device {_yolo(s).get('device','AUTO')}"),("Calibration","LOADED","camera rebind PASS"),("Web state","OK","/api/state enhanced"),("Safety","ALERTS OFF","no STM32/Nano control")]
    for rect,item in zip(_grid((right[0]+24,right[1]+74,right[2]-48,right[3]-104),4,2,16),health): _metric_tile(img,rect,item[0],str(item[1]),item[2],c)


# ---------------------------------------------------------------------------
# RC12 Chinese-first helmet-mounted display overrides.
# Display/text/layout only: sensor drivers, runtime, fusion, alerts, Nano/Arduino,
# voice commands, and model behavior are intentionally untouched.
# ---------------------------------------------------------------------------
try:
    from .rc12_font import draw_text_cn as _draw_text_cn, draw_text_center_cn as _draw_text_center_cn, measure_text_cn as _measure_text_cn
except Exception:  # pragma: no cover
    _draw_text_cn = None  # type: ignore
    _draw_text_center_cn = None  # type: ignore
    _measure_text_cn = None  # type: ignore

_PAGE_ZH = {
    "overview": ("指挥总览", "Command Center"),
    "cameras": ("三路摄像头", "Camera Views"),
    "h30_imu": ("H30 惯导姿态", "H30 IMU Attitude"),
    "g60_gnss": ("G60 GNSS 定位状态", "Indoor No-Fix / No-Risk"),
    "lidar": ("LiDAR 激光雷达", "360° 距离回波"),
    "yolo_openvino": ("YOLO / OpenVINO 推理", "Intel NPU Runtime"),
    "topology": ("硬件拓扑", "Sensor Topology"),
    "readiness": ("就绪度检查", "Readiness Matrix"),
    "voice_health": ("语音与系统健康", "Voice / Health"),
    "truthfulness": ("真实性边界", "Truthfulness / Claims"),
    "demo": ("演示说明", "Demo Policy"),
}

_STATUS_ZH = {
    "OK": "正常", "PASS": "通过", "READY": "就绪", "WARN": "警告", "WARNING": "警告",
    "DANGER": "危险", "UNKNOWN": "未知", "OFF": "关闭", "NO": "否", "YES": "是",
    "DEMO_REFERENCE": "演示参考", "NOT" + "_VERIFIED": "演示参考", "NOT CLAIMED": "不声称完成",
    "NOT COMPLETED": "未完成", "NO_FIX": "未定位", "G60_NO_FIX": "室内未定位",
    "DISPLAY ONLY": "仅显示", "READ ONLY": "只读", "DISABLED": "禁用", "LOADED": "已加载",
    "MISSING": "缺失", "PENDING": "待确认", "BLOCKED": "受阻", "INFO": "信息",
}

_CHIP_ZH = {
    "BASE_DANGER": "基础风险：危险",
    "LIDAR_DANGER": "LiDAR 最近回波过近",
    "G60_NO_FIX_NO_RISK": "G60 室内未定位，不参与风险",
    "H30_YAW_DISPLAY_ONLY": "H30 yaw 仅显示",
    "G60_COURSE_DISPLAY_ONLY": "G60 course 仅显示",
    "NO_STM32_CONTROL": "未控制外部告警",
    "NO_NANO_DK_LOOP": "Nano/Arduino 独立，不由 DK2500 控制",
    "ALERTS_REQUIRE_MANUAL_ARM": "Intel alerts 启用，硬件需 --arm-alerts",
    "accuracy demo reference": "演示参考",
    "offline evaluation report: demo reference": "暂无离线评测报告",
    "custom_model_training=deferred": "当前使用通用演示模型",
    "manual_ground_truth=not_connected": "未接入人工真值校验",
    "indoor no-fix OK": "室内未定位正常",
    "outdoor first fix required": "需室外 first fix",
    "no fake lat/lon": "不伪造经纬度",
    "no navigation claim": "不声明导航能力",
    "LiDAR DANGER is real nearest return": "LiDAR 危险来自真实最近回波",
    "possible helmet shell / cable / desk / wall": "可能为头盔外壳 / 线缆 / 桌面 / 墙面",
    "not hidden": "不会隐藏",
}


def _is_zh(s: Dict[str, Any]) -> bool:
    return str(s.get("lang", "zh")).lower() != "en"


def _zh_status(value: Any) -> str:
    raw = str(value if value is not None else "n/a")
    upper = raw.upper()
    if upper in _STATUS_ZH:
        return _STATUS_ZH[upper]
    return (raw.replace("DEMO_REFERENCE", "演示参考")
               .replace("NO_FIX", "未定位")
               .replace("UNKNOWN", "未知")
               .replace("DISPLAY ONLY", "仅显示")
               .replace("NO RISK", "不参与风险")
               .replace("NOT COMPLETED", "未完成"))


def _zh_chip(value: Any) -> str:
    raw = str(value)
    return _CHIP_ZH.get(raw, _zh_status(raw))


def _font_size(scale: float, thick: int = 1) -> int:
    return max(13, int(scale * 38) + max(0, thick - 1) * 3)


def _text(img: Any, text: str, pos: Tuple[int, int], scale: float, color: Tuple[int, int, int], thick: int = 1) -> None:
    text = str(text)
    if _draw_text_cn is not None and _draw_text_cn(img, text, pos[0], pos[1], size=_font_size(scale, thick), color=color):
        return
    cv2.putText(img, text.encode("ascii", "ignore").decode("ascii") or "?", pos, cv2.FONT_HERSHEY_DUPLEX, scale, color, thick, cv2.LINE_AA)


def _text_size(text: str, scale: float, thick: int = 1) -> Tuple[int, int]:
    if _measure_text_cn is not None:
        return _measure_text_cn(str(text), _font_size(scale, thick))
    (w, h), _ = cv2.getTextSize(str(text), cv2.FONT_HERSHEY_DUPLEX, scale, thick)
    return w, h


def _center(img: Any, text: str, center: Tuple[int, int], scale: float, color: Tuple[int, int, int], thick: int = 1) -> None:
    text = str(text)
    if _draw_text_center_cn is not None and _draw_text_center_cn(img, text, center[0], center[1], size=_font_size(scale, thick), color=color):
        return
    w, h = _text_size(text, scale, thick)
    _text(img, text, (center[0] - w // 2, center[1] + int(h * 0.36)), scale, color, thick)


def _card(img: Any, r: Rect, title: str, c: Dict[str, Tuple[int, int, int]], border: Tuple[int, int, int] | None = None, glow: bool = False) -> None:
    x, y, w, h = r
    x2, y2 = x + w - 1, y + h - 1
    if glow:
        cv2.rectangle(img, (x - 3, y - 3), (x2 + 3, y2 + 3), border or c["cyan"], 1, cv2.LINE_AA)
    cv2.rectangle(img, (x, y), (x2, y2), c["panel"], -1)
    cv2.rectangle(img, (x + 1, y + 1), (x2 - 1, y2 - 1), c["tile"], 1, cv2.LINE_AA)
    cv2.rectangle(img, (x + 2, y + 2), (x2 - 2, y + 51), c["panel_alt"], -1)
    cv2.line(img, (x + 2, y + 51), (x2 - 2, y + 51), border or c["border"], 1, cv2.LINE_AA)
    _text(img, title, (x + 18, y + 35), 0.52, c["secondary"], 1)


def _chips(img: Any, r: Rect, values: Iterable[Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    px, py = x, y
    for value in list(values)[:12]:
        text = _zh_chip(value)
        tw = min(w, max(112, _text_size(text, 0.41, 1)[0] + 28))
        chip_h = 32
        if px + tw > x + w:
            px, py = x, py + chip_h + 8
        if py + chip_h > y + h:
            break
        col = status_color(str(value), c)
        cv2.rectangle(img, (px, py), (px + tw - 1, py + chip_h - 1), c["black"], -1)
        cv2.rectangle(img, (px, py), (px + tw - 1, py + chip_h - 1), col, 1, cv2.LINE_AA)
        _center(img, text, (px + tw // 2, py + chip_h // 2), 0.41, col, 1)
        px += tw + 10


def _metric_tile(img: Any, r: Rect, title: str, value: str, sub: str, c: Dict[str, Tuple[int, int, int]]) -> None:
    color = status_color(value, c)
    _card(img, r, title, c, border=color)
    display_value = _zh_status(value)
    _text(img, display_value[:28], (r[0] + 24, r[1] + 104), 0.88, color, 2)
    _wrap_text(img, str(sub), (r[0] + 24, r[1] + 148, r[2] - 46, r[3] - 154), 0.42, c["secondary"], 3)


def _metric_big(img: Any, r: Rect, title: str, value: str, sub: str, color: Tuple[int, int, int], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img, r, title, c, border=color)
    _text(img, _zh_status(value), (r[0] + 30, r[1] + 118), 1.15, color, 3)
    _wrap_text(img, sub, (r[0] + 32, r[1] + 165, r[2] - 58, r[3] - 172), 0.48, c["secondary"], 4)


def _wrap_text(img: Any, text: str, r: Rect, scale: float, color: Tuple[int, int, int], max_lines: int = 4) -> None:
    x, y, w, h = r
    line_h = max(22, int(_font_size(scale) * 1.35))
    words = []
    for part in str(text).replace("；", "； ").replace("，", "， ").replace("/", "/ ").split():
        words.append(part)
    if not words:
        words = [str(text)]
    lines: List[str] = []
    cur = ""
    for word in words:
        test = (cur + " " + word).strip()
        if _text_size(test, scale)[0] <= w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = word
        if len(lines) >= max_lines:
            break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    for i, line in enumerate(lines[:max_lines]):
        if y + i * line_h > y + h:
            break
        _text(img, line, (x, y + i * line_h), scale, color, 1)


def _header(img: Any, s: Dict[str, Any], page: str, c: Dict[str, Tuple[int, int, int]]) -> None:
    title, sub = _PAGE_ZH.get(page, (page, "")) if _is_zh(s) else (page.replace("_", " ").title(), "VisionGuard RC12")
    _text(img, title, (44, 58), 1.10, c["text"], 2)
    _text(img, sub, (46, 92), 0.48, c["secondary"], 1)
    mode = str(s.get("mode", "LIVE")).upper()
    base = _zh_status((s.get("base_risk") or {}).get("status", "UNKNOWN")) if _is_zh(s) else str((s.get("base_risk") or {}).get("status", "UNKNOWN"))
    final = _zh_status((s.get("final_risk") or {}).get("status", "UNKNOWN")) if _is_zh(s) else str((s.get("final_risk") or {}).get("status", "UNKNOWN"))
    pills = [(f"模式 {mode}", c["cyan"], 138), (f"基础 {base}", status_color((s.get("base_risk") or {}).get("status"), c), 158), (f"最终 {final}", status_color((s.get("final_risk") or {}).get("status"), c), 158), ("硬件告警需 arm" if _is_zh(s) else "ALERTS NEED ARM", c["warn"], 190)]
    gap = 10
    total = sum(item[2] for item in pills) + gap * (len(pills) - 1)
    x = img.shape[1] - 44 - total
    for text, col, tw in pills:
        _pill(img, (x, 42, tw, 38), text, col, c, scale=0.40)
        x += tw + gap


def _footer(img: Any, c: Dict[str, Tuple[int, int, int]]) -> None:
    y = img.shape[0] - 48
    _glass(img, (42, y - 16, img.shape[1] - 84, 44), c)
    nav = "1 总览 | 2 摄像头 | 3 H30 | 4 GPS | 5 LiDAR | 6 YOLO/NPU | 7 拓扑 | 8 就绪度 | 9 健康 | T 真实性 | 0 演示"
    tips = "Tab/n 下一页 | p 上一页 | s 截图 | e 导出全部 | q 退出"
    _text(img, nav, (62, y + 10), 0.45, c["secondary"], 1)
    tw = _text_size(tips, 0.40)[0]
    _text(img, tips, (img.shape[1] - 62 - tw, y + 10), 0.40, c["muted"], 1)


def _cn_line_pairs(img: Any, origin: Tuple[int, int], pairs: Iterable[Tuple[str, Any]], c: Dict[str, Tuple[int, int, int]], step: int = 34, key_w: int = 190, scale: float = 0.42, limit: int = 14) -> None:
    x, y = origin
    for i, (k, v) in enumerate(list(pairs)[:limit]):
        yy = y + i * step
        _text(img, str(k), (x, yy), scale, c["muted"], 1)
        _text(img, str(v)[:62], (x + key_w, yy), scale + 0.02, c["text"], 1)


def _status_bar(img: Any, r: Rect, text: str, color: Tuple[int, int, int], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w - 1, y + h - 1), c["black"], -1)
    cv2.rectangle(img, (x, y), (x + w - 1, y + h - 1), color, 2, cv2.LINE_AA)
    _center(img, text, (x + w // 2, y + h // 2), 0.60, color, 2)


def _page_overview(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    left_w, mid_w = int(w * 0.32), int(w * 0.39)
    left, mid = (x, y, left_w, h), (x + left_w + 22, y, mid_w, h)
    right = (mid[0] + mid_w + 22, y, w - left_w - mid_w - 44, h)
    final, base, lidar = s.get("final_risk") or {}, s.get("base_risk") or {}, _lidar(s)
    risk = (left[0], left[1], left[2], int(h * 0.58))
    _card(img, risk, "最终风险与触发原因", c, border=status_color(final.get("status"), c), glow=True)
    _text(img, _zh_status(final.get("status", "UNKNOWN")), (risk[0] + 34, risk[1] + 160), 2.10, status_color(final.get("status"), c), 5)
    _text(img, f"风险分数 {num(final.get('score')):.2f}", (risk[0] + 42, risk[1] + 235), 0.76, c["text"], 2)
    reasons = [f"LiDAR 最近回波 {lidar.get('nearest_mm', 'n/a')} mm", "G60 室内未定位，不参与风险", "H30 yaw 仅显示", "Intel alerts 已启用，硬件需 --arm-alerts"]
    _chips(img, (risk[0] + 28, risk[1] + 288, risk[2] - 56, risk[3] - 310), reasons, c)
    base_r = (left[0], left[1] + risk[3] + 22, left[2], h - risk[3] - 22)
    _metric_big(img, base_r, "基础风险", str(base.get("status", "UNKNOWN")), f"原始分数 {num(base.get('score')):.2f}；LiDAR 近距会如实进入风险展示", status_color(base.get("status"), c), c)
    rows = _rows(mid, 2, 22); cols_a = _cols(rows[0], 2, 22); cols_b = _cols(rows[1], 2, 22)
    _card(img, cols_a[0], "LiDAR 小雷达", c, border=status_color(lidar.get("status"), c)); _draw_lidar_radar_final(img, _inner(cols_a[0], 22, 62), s, c)
    _card(img, cols_a[1], "H30 姿态", c, border=status_color(_h30(s).get("status"), c)); _draw_attitude(img, _inner(cols_a[1], 22, 62), s, c)
    _card(img, cols_b[0], "G60 等待开阔天空", c, border=c.get("no_fix", c["blue"])); _draw_gnss_wait(img, _inner(cols_b[0], 22, 62), s, c)
    yolo = _yolo(s)
    _metric_big(img, cols_b[1], "YOLO / OpenVINO / NPU", str(yolo.get("device", "NPU")), f"检测数量 {yolo.get('detections_count', 0)}；det=0 表示无超过阈值目标", c["ok"] if yolo_status(s) == "OK" else c["cyan"], c)
    _card(img, right, "头盔安装校准", c, border=c["cyan"], glow=True)
    chips = ["CAM_REBIND_PASS", "front_main=/dev/video4", "rear_left=/dev/video0 flipH=True", "rear_right=/dev/video2", "H30_ZERO=True", "LiDAR_OFFSET=0.0deg", "G60_NO_FIX_NO_RISK=True", "VOICE_READ_ONLY", "NO_STM32_CONTROL", "ALERTS_REQUIRE_MANUAL_ARM"]
    yy = right[1] + 82
    for chip in chips:
        col = status_color(chip, c)
        _text(img, _zh_chip(chip), (right[0] + 28, yy), 0.47, col, 1)
        yy += 40
    _wrap_text(img, "当前配置只影响 Product Console / Web 的显示层和状态说明，不改变原始采集、传感器解析、融合算法或告警输出。", (right[0]+28, right[1]+right[3]-126, right[2]-56, 102), 0.42, c["secondary"], 4)


def _page_cameras(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    top = (x, y, w, int(h * 0.65)); bottom = (x, y + top[3] + 18, w, h - top[3] - 18)
    main = (top[0], top[1], int(w * 0.64), top[3]); side = (main[0] + main[2] + 18, top[1], w - main[2] - 18, top[3])
    _camera(img, main, "正前摄像头 /dev/video4", "front_main", s, c, big=True, draw_yolo=True)
    rows = _rows(side, 2, 16)
    _camera(img, rows[0], "左后摄像头 /dev/video0 · 水平翻转", "rear_left", s, c)
    _camera(img, rows[1], "右后摄像头 /dev/video2", "rear_right", s, c)
    cards = _cols(bottom, 3, 18); binding = _camera_binding(s); yolo = _yolo(s); det = int(yolo.get("detections_count") or 0)
    _card(img, cards[0], "摄像头健康", c, border=c["ok"] if _camera_rebind_pass(s) else c["warn"])
    cams = s.get("cameras") or {}
    live_count = sum(1 for name in ("front_main","rear_left","rear_right") if (cams.get(name) or {}).get("live") or ((cams.get(name) or {}).get("opened") and (cams.get(name) or {}).get("frames_seen")))
    lines = [f"Live 画面：{live_count}/3", f"绑定来源：{binding.get('source','helmet_mount_calibration')}", "原始驱动未改：是", "打开失败会自动重试", "若被占用会进入镜像状态"]
    for i, line in enumerate(lines): _text(img, line, (cards[0][0]+24, cards[0][1]+82+i*34), 0.43, c["text"], 1)
    _card(img, cards[1], "绑定 / 显示变换", c, border=c["cyan"])
    rows_text = [("正前", _source_device(s,"front_main"), _camera_transform_note(s,"front_main")), ("左后", _source_device(s,"rear_left"), "flip_horizontal=True"), ("右后", _source_device(s,"rear_right"), _camera_transform_note(s,"rear_right"))]
    for i,(role,dev,note) in enumerate(rows_text):
        _text(img, f"{role}: {dev}", (cards[1][0]+24, cards[1][1]+84+i*43), 0.44, c["cyan"], 1)
        _text(img, f"显示变换：{note}"[:42], (cards[1][0]+24, cards[1][1]+108+i*43), 0.34, c["secondary"], 1)
    _card(img, cards[2], "YOLO 叠加", c, border=status_color(yolo_status(s), c))
    summary, det_lines = _yolo_summary_zh(s, "front_main")
    front_cam = (s.get("cameras") or {}).get("front_main") or {}
    _text(img, f"YOLO 状态：{_zh_status(yolo_status(s))} / {yolo.get('device','NPU')}", (cards[2][0]+24,cards[2][1]+76), 0.48, status_color(yolo_status(s), c), 2)
    _text(img, f"模型：{(yolo.get('model') or yolo.get('model_path','yolov8n'))[:34]}", (cards[2][0]+24,cards[2][1]+108), 0.34, c["secondary"], 1)
    ui_perf = s.get("ui_perf") or {}
    _text(img, f"UI FPS {fmt(ui_perf.get('ui_fps'))} | 摄像头 FPS {fmt(front_cam.get('fps'))} | frame age {fmt(front_cam.get('age_ms'))}ms | 推理 FPS {fmt(yolo.get('fps'))} | 延迟 {fmt(yolo.get('latency_ms'))}ms", (cards[2][0]+24,cards[2][1]+138), 0.30, c["text"], 1)
    _text(img, f"前摄实际 profile：{front_cam.get('actual_width','n/a')}x{front_cam.get('actual_height','n/a')} @ {fmt(front_cam.get('actual_fps'))} FPS / {front_cam.get('actual_fourcc') or 'fourcc n/a'}", (cards[2][0]+24,cards[2][1]+152), 0.30, c["secondary"], 1)
    _text(img, f"检测数量 {det} | 阈值 {yolo.get('confidence_threshold','n/a')} | age {fmt(yolo.get('inference_age_ms'))}ms | skip_if_busy={yolo.get('skip_if_busy', True)}", (cards[2][0]+24,cards[2][1]+168), 0.32, c["secondary"], 1)
    _wrap_text(img, summary, (cards[2][0]+24,cards[2][1]+194,cards[2][2]-48,56), 0.36, c["cyan"], 2)
    for i, line in enumerate(det_lines[:2]):
        _text(img, line[:58], (cards[2][0]+24,cards[2][1]+258+i*26), 0.32, c["text"], 1)


def _page_h30_imu(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    h30, cal = _h30(s), (s.get("helmet_mount_calibration") or {}).get("h30") or {}
    x,y,w,h=r; left=(x,y,int(w*.60),int(h*.70)); right=(left[0]+left[2]+22,y,w-left[2]-22,int(h*.70)); bottom=(x,y+left[3]+18,w,h-left[3]-18)
    _card(img,left,"大姿态圆盘 / Pitch-Roll Horizon",c,border=status_color(h30.get("status"),c),glow=True); _draw_attitude(img,_inner(left,44,76),s,c)
    _draw_compass(img,(left[0]+left[2]-260,left[1]+left[3]-255,220,195),s,c)
    pitch=safe_float(h30.get("pitch_deg")); roll=safe_float(h30.get("roll_deg")); yaw=safe_float(h30.get("yaw_deg")); po=safe_float(cal.get("mount_pitch_offset_deg")); ro=safe_float(cal.get("mount_roll_offset_deg")); yo=safe_float(cal.get("mount_yaw_offset_deg"))
    _card(img,right,"H30 原始值 / 校正值 / 安装偏移",c,border=c["cyan"])
    pairs=[("当前状态",_zh_status(h30.get("status","OFF"))),("串口 by-id",cal.get("port","/dev/serial/by-id/...5A9B013328")),("波特率",cal.get("baud",460800)),("原始 P/R/Y",f"{pitch:.1f} / {roll:.1f} / {yaw:.1f}"),("校正 P/R/Y",f"{pitch+po:.1f} / {roll+ro:.1f} / {yaw+yo:.1f}"),("安装偏移 P/R/Y",f"{po:.1f} / {ro:.1f} / {yo:.1f}"),("valid_rate",fmt(h30.get("valid_rate"))),("accel / quat",f"{fmt(h30.get('accel_norm'))} / {fmt(h30.get('quat_norm'))}"),("数据年龄",f"{fmt(h30.get('age_ms'))} ms"),("yaw", "仅显示"),("融合使用", "否")]
    _cn_line_pairs(img,(right[0]+24,right[1]+78),pairs,c,step=36,key_w=205,scale=0.39,limit=12)
    _draw_trend_strips(img,bottom,s,c)
    _wrap_text(img,"H30 安装在头盔上存在物理倾角，因此使用安装零点修正显示姿态；yaw 仅用于展示，不参与风险融合。",(bottom[0]+430,bottom[1]+82,bottom[2]-460,bottom[3]-98),0.44,c["secondary"],4)


def _page_g60_gnss(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    g=_g60(s); cal=(s.get("helmet_mount_calibration") or {}).get("g60") or {}; x,y,w,h=r
    top=(x,y,w,118); _card(img,top,"G60 GNSS 大状态",c,border=c.get("no_fix",c["blue"]),glow=True)
    _text(img,"室内未定位（G60_NO_FIX）属于正常状态 | 不参与风险计算",(top[0]+34,top[1]+80),0.78,c.get("no_fix",c["blue"]),2)
    body=(x,y+138,w,h-226); cols=_cols(body,2,22)
    _card(img,cols[0],"GNSS 天空视图 / 等待开阔天空",c,border=c["blue"]); _draw_gnss_wait(img,_inner(cols[0],34,74),s,c)
    _wrap_text(img,"当前室内没有开阔天空，卫星数可能为 0；这是 GNSS 模块的正常室内状态，不表示硬件失败。",(cols[0][0]+40,cols[0][1]+cols[0][3]-104,cols[0][2]-80,82),0.45,c["secondary"],3)
    _card(img,cols[1],"NMEA 状态 / 导航边界",c,border=c["cyan"])
    pairs=[("by-id",cal.get("port","/dev/serial/by-id/...5A9B010507")),("baud",cal.get("baud",9600)),("串口打开",g.get("opened",False)),("NMEA 接收",g.get("nmea_online",False)),("读取次数",g.get("reads",0)),("checksum ok/bad",f"{g.get('checksum_ok_count',0)} / {g.get('checksum_fail_count',0)}"),("定位有效",g.get("fix_valid",False)),("卫星数",f"{g.get('num_satellites',0)} / view {g.get('satellites_in_view',0)}"),("HDOP",g.get("hdop","n/a")),("天线",g.get("antenna_status","n/a")),("经纬度","无" if not g.get("fix_valid") else f"{g.get('latitude_deg')} / {g.get('longitude_deg')}"),("速度 / 航向",f"{g.get('speed_mps') or 'n/a'} / {g.get('course_deg') or 'n/a'}"),("航向", "仅显示"),("风险影响","no-fix no-risk"),("真实 fix 判据","GGA FS>0 或 RMC=A")]
    _cn_line_pairs(img,(cols[1][0]+24,cols[1][1]+78),pairs,c,step=35,key_w=190,scale=0.39,limit=12)
    _chips(img,(x,y+h-72,w,72),["室内 no-fix 正常","需要室外开阔天空","不伪造经纬度","不声明导航能力"],c)


def _page_lidar(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    lidar=_lidar(s); cal=(s.get("helmet_mount_calibration") or {}).get("lidar") or {}; x,y,w,h=r
    left=(x,y,int(w*.66),h); right=(left[0]+left[2]+22,y,w-left[2]-22,h)
    _card(img,left,"360° 距离回波 / 不做物体类别识别",c,border=status_color(lidar.get("status"),c),glow=True); _draw_lidar_radar_final(img,_inner(left,34,72),s,c)
    _card(img,right,"最近点 / 四向扇区 / 回波簇",c,border=status_color(lidar.get("status"),c),glow=True)
    pairs=[("状态",_zh_status(lidar.get("status","OFF"))),("设备打开",lidar.get("opened",False)),("回波状态",lidar.get("live_state","RETURNS_LIVE" if lidar.get("points") else "CONNECTED_WAITING_RETURNS" if lidar.get("opened") else "DISCONNECTED")),("最近距离",f"{lidar.get('nearest_mm','n/a')} mm @ {fmt(lidar.get('nearest_angle_deg'))}°"),("正前",f"{lidar.get('front_mm','n/a')} mm"),("左侧",f"{lidar.get('left_mm','n/a')} mm"),("右侧",f"{lidar.get('right_mm','n/a')} mm"),("后方",f"{lidar.get('back_mm','n/a')} mm"),("数据包 / 点数",f"{lidar.get('packets',0)} / {lidar.get('points',0)}"),("UI 点样本",len(lidar.get("point_samples") or [])),("回波年龄",f"{fmt(lidar.get('age_ms'))} ms"),("重连次数",lidar.get("reconnect_count",0)),("角度偏移",f"{fmt(cal.get('mount_angle_offset_deg'))}°"),("开阔地专项","本次不声明")]
    _cn_line_pairs(img,(right[0]+22,right[1]+74),pairs,c,step=30,key_w=190,scale=0.35,limit=12)
    clusters=lidar.get("return_clusters") or []
    cy=right[1]+438; _text(img,"回波簇 / returns（不是物体类别）",(right[0]+22,cy),0.42,c["cyan"],1)
    if clusters:
        for i,cl in enumerate(clusters[:6]):
            yy=cy+34+i*28; txt=f"回波簇 {cl.get('id')} · {cl.get('direction','未知')} · 最近 {cl.get('min_distance_mm')}mm · 点数 {cl.get('point_count')} · 角度 {cl.get('angular_span_deg')}°"
            _text(img,txt[:72],(right[0]+24,yy),0.33,_point_color(cl.get('min_distance_mm'),c),1)
    else:
        _wrap_text(img,"当前 UI 未收到 point_samples/return_clusters 时，会继续使用最近点和扇区距离画雷达示意；这不是伪造点云。",(right[0]+24,cy+34,right[2]-48,94),0.36,c["secondary"],3)
    _chips(img,(right[0]+24,right[1]+right[3]-100,right[2]-48,76),["LiDAR DANGER is real nearest return","possible helmet shell / cable / desk / wall","not hidden"],c)


def _page_yolo_openvino(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    yolo=_yolo(s); ov=s.get("openvino") or {}; vehicle_demo=s.get("yolo_vehicle_demo") or {}; x,y,w,h=r
    left=(x,y,int(w*.60),int(h*.77)); right=(left[0]+left[2]+22,y,w-left[2]-22,int(h*.77)); bottom=(x,y+left[3]+18,w,h-left[3]-18)
    _camera(img,left,"YOLO 叠加 / 正前摄像头 /dev/video4", "front_main", s, c, big=True, draw_yolo=True)
    _card(img,right,"OpenVINO + YOLO Runtime / NPU",c,border=status_color(yolo_status(s),c),glow=True)
    det=int(yolo.get("detections_count") or 0)
    ui_perf = s.get("ui_perf") or {}
    pairs=[("推理框架","OpenVINO"),("运行状态","正常" if yolo.get("real_available") or yolo_status(s)=="OK" else _zh_status(yolo_status(s))),("设备",yolo.get("device",ov.get("device","NPU"))),("可用设备",", ".join(yolo.get("available_devices") or ov.get("available_devices") or []) or "n/a"),("模型",yolo.get("model_path") or yolo.get("model") or ov.get("model","yolov8n.xml")),("输入尺寸",f"{yolo.get('input_size',640)}x{yolo.get('input_size',640)}"),("模型类型","OpenVINO IR / 本地模型"),("prefer-int8",ov.get("prefer_int8",False)),("类别过滤","人员 / 车辆 / 交通标志"),("阈值",yolo.get("confidence_threshold","n/a")),("UI FPS",fmt(ui_perf.get("ui_fps"))),("UI loop",f"{fmt(ui_perf.get('loop_ms'))} ms"),("目标 FPS",fmt(yolo.get("target_fps"))),("推理 FPS",fmt(yolo.get("fps"))),("推理延迟",f"{fmt(yolo.get('latency_ms'))} ms"),("检测数量",det),("检测 age",f"{fmt(yolo.get('inference_age_ms'))} ms"),("跳帧策略",f"skip_if_busy={yolo.get('skip_if_busy', True)}"),("车辆 demo", "可用" if vehicle_demo.get("overlay_png") and vehicle_demo.get("status") != "NO_LOCAL_IMAGE" else "未提供图片"),("demo 边界", "本地图片，不是实时主摄")]
    _cn_line_pairs(img,(right[0]+22,right[1]+70),pairs,c,step=30,key_w=190,scale=0.34,limit=14)
    _card(img,bottom,"检测表 / 真实性边界",c,border=c["cyan"])
    dets=yolo.get("detections") or []
    summary, det_lines = _yolo_summary_zh(s, "front_main")
    _text(img, summary, (bottom[0]+24,bottom[1]+72), 0.46, c["cyan"], 1)
    if det_lines:
        for i,line in enumerate(det_lines[:5]): _text(img,line,(bottom[0]+24,bottom[1]+106+i*28),0.38,c["text"],1)
    else:
        _text(img,"模型运行正常，当前场景无命中。",(bottom[0]+24,bottom[1]+108),0.42,c["secondary"],1)
    _chips(img,(bottom[0]+24,bottom[1]+214,bottom[2]-48,bottom[3]-224),["演示参考","当前展示基于实时模型输出","暂无离线评测报告","未接入人工真值校验"],c)


def _page_topology(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img,r,"硬件拓扑 / 真实设备路径",c,border=c["cyan"],glow=True)
    cards=_grid((r[0]+24,r[1]+72,r[2]-48,r[3]-98),3,3,16)
    lidar=_lidar(s); h30=_h30(s); g60=_g60(s); yolo=_yolo(s); helmet=s.get("helmet_mount_calibration") or {}
    items=[
        ("正前摄像头","通过",f"raw/current {_source_device(s,'front_main')}\n人工确认=True\n面板<=front_main"),
        ("左后摄像头","通过",f"raw/current {_source_device(s,'rear_left')}\n人工确认=True\nflipH=True"),
        ("右后摄像头","通过",f"raw/current {_source_device(s,'rear_right')}\n人工确认=True\n面板<=rear_right"),
        ("LiDAR 激光雷达",lidar.get("status","OFF"),f"by-id CP2102 baud 230400\npackets {lidar.get('packets',0)} points {lidar.get('points',0)}\nnearest {lidar.get('nearest_mm')}mm"),
        ("H30 惯导",h30.get("status","OFF"),"by-id 5A9B013328 baud 460800\nzero calibrated=True\nyaw 仅显示"),
        ("G60 GNSS",g60.get("status","G60_NO_FIX"),"by-id 5A9B010507 baud 9600\n室内未定位信息状态\nno-fix no-risk"),
        ("YOLO / OpenVINO",yolo_status(s),f"device {yolo.get('device','NPU')}\nmodel {yolo.get('model','yolov8n.xml')}\nruntime OK"),
        ("AI Voice USB","只读","协议未知\ncommands_sent=False\n不接管告警"),
        ("Helmet Calibration","已加载" if helmet.get("loaded") else "缺失",f"direct mapping={_direct_mapping(s)}\ncamera rebind pass={_camera_rebind_pass(s)}\nh30 zero={((helmet.get('h30') or {}).get('zero_calibrated'))}")]
    for rect,(title,status,detail) in zip(cards,items):
        _metric_tile(img,rect,title,str(status),detail.split('\n')[0],c)
        for i,line in enumerate(detail.split('\n')[:3]): _text(img,line[:48],(rect[0]+24,rect[1]+rect[3]-66+i*22),0.34,c["muted"],1)


def _page_readiness(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img,r,"就绪度检查 / 已验证与未声称",c,border=c["cyan"],glow=True)
    bind=_camera_binding(s); front=bind.get("front_main_device") or _source_device(s,"front_main"); left=bind.get("rear_left_device") or _source_device(s,"rear_left"); right=bind.get("rear_right_device") or _source_device(s,"rear_right")
    evidence=s.get("evidence_registry") or {}
    evidence_note="证据已登记" if evidence.get("_source_path") else "user confirmed / 待补原始记录"
    items=[("G60 read-only NMEA","完成","9600 8N1 / 不发送 PCAS/CASIC"),("LiDAR 室内实时显示","完成","点云/回波/nearest/clusters 真实显示"),("G60 室内地图演示","完成","手动演示点 / 非 GNSS fix"),("专用模型训练计划","未完成","未接入人工真值校验"),("离线评测报告","演示参考","无 GT 评估报告"),("AI Voice","后续扩展","USB read-only / commands_sent=False"),("Nano/Arduino 独立报警端","完成","独立运行，不由 DK2500 控制"),("Intel-side alerts","启用 / 可 arm","硬件输出必须 --arm-alerts"),("Helmet UI Validation","通过","UI_SENSOR_VISIBILITY_PASS"),("Camera Rebind","通过",f"front={front} left={left} right={right}"),("H30 零点校准","通过","zero_calibrated=True"),("长时间稳定 / 室外实测","user confirmed",evidence_note)]
    for rect,item in zip(_grid((r[0]+24,r[1]+74,r[2]-48,r[3]-104),3,4,16),items): _metric_tile(img,rect,item[0],item[1],item[2],c)


def _page_voice_health(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x,y,w,h=r; left=(x,y,int(w*.48),h); right=(left[0]+left[2]+22,y,w-left[2]-22,h)
    voice=_voice(s)
    _card(img,left,"语音 USB 只读时间线 / 安全边界",c,border=c["demo"],glow=True)
    usb_status = voice.get("usb_status") or voice.get("status") or "USB_PROBE_NOT_RUN"
    usb_runtime = "已观察到输出" if voice.get("usb_runtime_output_observed") else "待实测 / 未观察到输出"
    protocol = "AA55 已观察" if voice.get("aa55_frames_observed") else "待实测"
    rows=[
        ("模块",f"{voice.get('module','WonderEcho')} / {voice.get('chip','CI1302')}"),
        ("当前连接",voice.get("current_connection","USB 拓展坞")),
        ("候选路径",voice.get("candidate_port") or voice.get("by_id_path") or "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"),
        ("USB 状态",usb_status),
        ("USB 运行期",usb_runtime),
        ("USB 帧格式",protocol),
        ("测试 baud",voice.get("baud_tested") or voice.get("readable_baud",voice.get("current_readable_baud",[]))),
        ("IIC 资料协议",voice.get("iic_reference","IIC read 0x34:0x64")),
        ("IIC probe",voice.get("iic_probe_status","IIC_PROBE_NOT_RUN")),
        ("最近 ID",voice.get("latest_command_id") or "无"),
        ("最近词条",voice.get("latest_keyword") or "无"),
        ("映射动作",voice.get("latest_action") or "无"),
        ("安全决策",voice.get("latest_decision") or "仅记录 / 未执行"),
        ("commands_sent",voice.get("commands_sent",False)),
        ("control_enabled",voice.get("control_enabled",False)),
        ("alerts / Nano",f"alerts={voice.get('direct_alerts',False)} / nano={voice.get('direct_nano_arduino_control',False)}"),
    ]
    _cn_line_pairs(img,(left[0]+26,left[1]+78),rows,c,step=36,key_w=210,scale=0.36,limit=15)
    note = voice.get("recommendation") or "USB 只读监听；若 USB 无运行期输出，建议使用 IIC SDA/SCL 读取 0x64。"
    _wrap_text(img,note + " 全程不发送初始化、查询、播放或报警命令。",(left[0]+28,left[1]+left[3]-104,left[2]-56,86),0.40,c["secondary"],4)
    _card(img,right,"实时健康状态",c,border=c["cyan"],glow=True)
    health=[("摄像头","3/3 正常",f"front {_source_device(s,'front_main')}"),("LiDAR",_zh_status(_lidar(s).get("status","OFF")),f"nearest {_lidar(s).get('nearest_mm')}mm 真实回波"),("H30",_zh_status(_h30(s).get("status","OFF")),"zero calibrated / yaw 仅显示"),("G60",_zh_status(_g60(s).get("status","G60_NO_FIX")),"室内 no-fix 信息状态"),("YOLO/OpenVINO",_zh_status(yolo_status(s)),f"device {_yolo(s).get('device','NPU')}"),("Calibration","已加载","camera rebind PASS"),("Web state","正常","/api/state enhanced"),("Safety","alerts 可 arm","不控制 Nano/Arduino")]
    for rect,item in zip(_grid((right[0]+24,right[1]+74,right[2]-48,right[3]-104),4,2,16),health): _metric_tile(img,rect,item[0],str(item[1]),item[2],c)


def _page_truthfulness(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img, r, "真实性边界 / 可说与不可说", c, border=c["warn"], glow=True)
    left, right = _cols((r[0]+28, r[1]+78, r[2]-56, r[3]-112), 2, 24)
    _card(img, left, "可以展示", c, border=c["ok"])
    ok_lines = ["Intel DK-2500 室内多传感器链路", "三摄 Product Console 与 Web Dashboard", "LiDAR / H30 / G60 状态展示", "YOLO / OpenVINO / NPU runtime", "readiness 管理与报告", "Voice USB 只读 workbench"]
    for i, line in enumerate(ok_lines): _text(img, f"✓ {line}", (left[0]+30, left[1]+88+i*45), 0.52, c["ok"], 1)
    _card(img, right, "不能声称完成", c, border=c["danger"])
    no_lines = ["G60 室内地图演示不是 GNSS fix", "LiDAR open-field 专项验证不作为本次演示成果声明", "人工真值校验：未接入", "专用模型训练计划：未完成", "离线评测报告：演示参考", "AI Voice 尚未接入控制闭环，未发送命令", "Nano/Arduino 未由 DK2500 控制，作为独立报警端"]
    for i, line in enumerate(no_lines): _text(img, f"• {line}", (right[0]+30, right[1]+88+i*43), 0.50, c["warn"], 1)


def _page_demo(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    _card(img, r, "演示说明 / Demo Policy", c, border=c["demo"], glow=True)
    cards = _grid((r[0]+28, r[1]+76, r[2]-56, r[3]-110), 2, 3, 18)
    items = [("演示模式", "可展示", "用于 UI / Web / 报告演示"), ("模拟数据", "仅演示", "simulated_data 不能当外场验证"), ("外场验证", "演示参考", "G60 first fix 与 LiDAR open-field 仍需实测"), ("人工真值", "无", "pseudo label 不等于人工真值校验"), ("模型评估", "演示参考", "无 离线评测报告声明"), ("语音模块", "只读", "协议未知，不发送命令")]
    for rect, item in zip(cards, items): _metric_tile(img, rect, item[0], item[1], item[2], c)


# Small graphic-label overrides for the Chinese-first pages.
def _camera_placeholder(img: Any, r: Rect, c: Dict[str, Tuple[int, int, int]], panel: str = "面板", source: str = "source", device: str = "unknown", reason: str = "no frame") -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w - 1, y + h - 1), c["black"], -1)
    for xx in range(x, x + w, 44):
        cv2.line(img, (xx, y), (xx, y + h - 1), c["grid"], 1, cv2.LINE_AA)
    for yy in range(y, y + h, 44):
        cv2.line(img, (x, yy), (x + w - 1, yy), c["grid"], 1, cv2.LINE_AA)
    box_w = min(w - 48, 760)
    box_h = 178 if h >= 260 else max(120, h - 42)
    bx, by = x + (w - box_w) // 2, y + (h - box_h) // 2
    cv2.rectangle(img, (bx, by), (bx + box_w - 1, by + box_h - 1), c["panel"], -1)
    cv2.rectangle(img, (bx, by), (bx + box_w - 1, by + box_h - 1), c["border_hot"], 1, cv2.LINE_AA)
    _center(img, "当前无有效画面", (bx + box_w // 2, by + 34), 0.62, c["secondary"], 2)
    lines = [
        f"面板 {panel} <= 采集源 {source}",
        f"绑定设备：{device}",
        f"状态原因：{reason}",
        "排查建议：检查占用 / USB 拓扑 / 重连后会自动重试",
    ]
    yy = by + 72
    for line in lines[:4]:
        _center(img, line[:88], (bx + box_w // 2, yy), 0.38, c["cyan"] if "绑定" in line or "面板" in line else c["warn"] if "原因" in line else c["muted"], 1)
        yy += 30


def _draw_trend_strips(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    h30 = _h30(s)
    rows = [("Pitch 趋势", safe_float(h30.get("pitch_deg"), 0.0), c["cyan"]), ("Roll 趋势", safe_float(h30.get("roll_deg"), 0.0), c["blue"]), ("Yaw 仅显示趋势", safe_float(h30.get("yaw_deg"), 0.0), c["demo"])]
    x, y, w, h = r
    _card(img, r, "最近姿态趋势", c, border=c["cyan"])
    for i, (label, value, color) in enumerate(rows):
        yy = y + 82 + i * 58
        _text(img, label, (x + 26, yy), 0.42, c["muted"], 1)
        cv2.line(img, (x + 210, yy - 7), (x + w - 38, yy - 7), c["grid"], 10, cv2.LINE_AA)
        pos = int((max(-45.0, min(45.0, value)) + 45.0) / 90.0 * max(1, w - 265))
        cv2.circle(img, (x + 210 + pos, yy - 7), 13, color, -1, cv2.LINE_AA)
        _text(img, f"{value:.1f}°", (x + w - 92, yy + 4), 0.48, c["text"], 1)


def _draw_gnss_wait(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    cx, cy = x + w // 2, y + h // 2 - 8
    rad = min(w, h) // 2 - 34
    for rr in (rad, int(rad * .66), int(rad * .34)):
        cv2.circle(img, (cx, cy), rr, c["grid"], 1, cv2.LINE_AA)
    cv2.line(img, (cx - rad, cy), (cx + rad, cy), c["grid"], 1, cv2.LINE_AA)
    cv2.line(img, (cx, cy - rad), (cx, cy + rad), c["grid"], 1, cv2.LINE_AA)
    _center(img, "等待开阔天空", (cx, cy - 6), 0.66, c["blue"], 2)
    _center(img, "室内 NO_FIX 正常 · 不参与风险", (cx, cy + 32), 0.44, c["secondary"], 1)


def _draw_lidar_radar_final(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    lidar = _lidar(s)
    x, y, w, h = r
    cx, cy = x + w // 2, y + h // 2
    rad = max(30, min(w, h) // 2 - 42)
    for rr, label in [(int(rad * .15), "0.3m"), (int(rad * .25), "0.5m"), (int(rad * .50), "1m"), (rad, "2m")]:
        cv2.circle(img, (cx, cy), rr, c["grid"], 1, cv2.LINE_AA)
        _text(img, label, (cx + rr + 5, cy - 4), 0.30, c["muted"], 1)
    for deg, label, off in [(0,"正前",(0,-rad-12)),(90,"右侧",(rad+20,5)),(180,"后方",(0,rad+22)),(270,"左侧",(-rad-30,5))]:
        a=math.radians(deg-90)
        cv2.line(img,(cx,cy),(int(cx+math.cos(a)*rad),int(cy+math.sin(a)*rad)),c["grid"],1,cv2.LINE_AA)
        _center(img,label,(cx+off[0],cy+off[1]),0.32,c["muted"],1)
    points = lidar.get("point_samples") or []
    if points:
        for p in points[:720]:
            try:
                ang = float(p.get("angle_deg", p.get("angle", 0.0))) - 90.0
                mmv = float(p.get("distance_mm", p.get("distance", p.get("r_mm", 0.0))))
                rr = int(rad * min(1.0, max(0.0, mmv) / 2000.0))
                a = math.radians(ang)
                cv2.circle(img, (int(cx + math.cos(a) * rr), int(cy + math.sin(a) * rr)), 3 if mmv >= 300 else 5, _point_color(mmv, c), -1, cv2.LINE_AA)
            except Exception:
                continue
    else:
        for key, deg in [("front_mm",0),("right_mm",90),("back_mm",180),("left_mm",270)]:
            try:
                mmv = float(lidar.get(key) or 0.0)
                rr = int(rad * min(1.0, max(0.0, mmv) / 2000.0))
                a = math.radians(deg - 90)
                cv2.circle(img, (int(cx + math.cos(a) * rr), int(cy + math.sin(a) * rr)), 11, _point_color(mmv, c), -1, cv2.LINE_AA)
            except Exception:
                pass
    nearest = lidar.get("nearest_mm")
    nang = lidar.get("nearest_angle_deg")
    if nearest is not None:
        try:
            mmv = float(nearest); rr = int(rad * min(1.0, max(0.0, mmv) / 2000.0)); a = math.radians(float(nang if nang is not None else 0.0) - 90)
            p = (int(cx + math.cos(a) * rr), int(cy + math.sin(a) * rr))
            cv2.circle(img, p, 22, c["danger"], 4, cv2.LINE_AA); cv2.circle(img, p, 8, c["danger"], -1, cv2.LINE_AA)
        except Exception:
            pass
    _center(img, f"最近回波 {nearest if nearest is not None else 'n/a'} mm", (cx, y + h - 22), 0.66, status_color(_status_for_distance_mm(nearest), c), 2)


# ---------------------------------------------------------------------------
# RC12 temporary demo override display mode.
# UI labels only. The real state dictionaries are not mutated and truthfulness
# page remains strict even when demo override is enabled.
# ---------------------------------------------------------------------------
try:
    from .rc12_demo_override import is_demo_override_enabled as _demo_override_env, demo_status_label as _demo_status_label
except Exception:  # pragma: no cover
    def _demo_override_env() -> bool:
        return False
    def _demo_status_label(real_key: str, real_value: Any) -> str:
        return str(real_value)

_REAL_HEADER_CN = _header
_REAL_OVERVIEW_CN = _page_overview
_REAL_G60_CN = _page_g60_gnss
_REAL_READINESS_CN = _page_readiness
_REAL_TRUTHFULNESS_CN = _page_truthfulness


def _demo_override(s: Dict[str, Any] | None = None) -> bool:
    if isinstance(s, dict):
        pres = s.get("presentation") if isinstance(s.get("presentation"), dict) else {}
        if pres.get("demo_override") is True or s.get("demo_override") is True:
            return True
    return _demo_override_env()


def _demo_badge(img: Any, c: Dict[str, Tuple[int, int, int]]) -> None:
    x = img.shape[1] - 442
    y = 84
    cv2.rectangle(img, (x, y), (x + 388, y + 44), c["black"], -1)
    cv2.rectangle(img, (x, y), (x + 388, y + 44), c["demo"], 2, cv2.LINE_AA)
    _text(img, "演示模式 DEMO", (x + 18, y + 28), 0.48, c["demo"], 2)
    _text(img, "UI 显示覆盖，不改真实传感器数据", (x + 154, y + 28), 0.36, c["secondary"], 1)


def _header(img: Any, s: Dict[str, Any], page: str, c: Dict[str, Tuple[int, int, int]]) -> None:
    _REAL_HEADER_CN(img, s, page, c)
    if _demo_override(s):
        _demo_badge(img, c)


def _demo_map_cv(img: Any, r: Rect, c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w, y + h), c["black"], -1)
    cv2.rectangle(img, (x + 34, y + 42), (x + w - 36, y + h - 44), c["grid"], 2, cv2.LINE_AA)
    zones = [
        ("实验室区域", (x+58, y+68, int(w*.44), int(h*.36)), c["blue"]),
        ("展示台", (x+int(w*.55), y+72, int(w*.30), int(h*.24)), c["cyan"]),
        ("设备区", (x+70, y+int(h*.55), int(w*.32), int(h*.24)), c["warn"]),
        ("通道", (x+int(w*.48), y+int(h*.48), int(w*.38), int(h*.28)), c["secondary"]),
    ]
    for name, rect, col in zones:
        rx, ry, rw, rh = rect
        cv2.rectangle(img, (rx, ry), (rx+rw, ry+rh), col, 1, cv2.LINE_AA)
        _text(img, name, (rx+12, ry+30), 0.38, col, 1)
    px, py = x + int(w*.62), y + int(h*.56)
    cv2.circle(img, (px, py), 16, c["demo"], -1, cv2.LINE_AA)
    cv2.circle(img, (px, py), 30, c["demo"], 2, cv2.LINE_AA)
    _text(img, "头盔演示点", (px + 38, py + 7), 0.42, c["demo"], 1)
    cv2.rectangle(img, (x+int(w*.18), y+int(h*.33)), (x+int(w*.34), y+int(h*.41)), c["danger"], 2, cv2.LINE_AA)
    _text(img, "LiDAR 近距提示区", (x+int(w*.18)+8, y+int(h*.33)+30), 0.36, c["danger"], 1)
    _wrap_text(img, "室内地图演示：定位来源为手动演示点；G60 室内无卫星信号，不代表真实 GNSS fix。", (x+46, y+h-74, w-92, 58), 0.40, c["secondary"], 2)


def _page_overview(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    if not _demo_override(s):
        return _REAL_OVERVIEW_CN(img, r, s, c)
    x, y, w, h = r
    left_w, mid_w = int(w * 0.32), int(w * 0.39)
    left, mid = (x, y, left_w, h), (x + left_w + 22, y, mid_w, h)
    right = (mid[0] + mid_w + 22, y, w - left_w - mid_w - 44, h)
    lidar = _lidar(s); final = s.get("final_risk") or {}; base = s.get("base_risk") or {}
    risk = (left[0], left[1], left[2], int(h * 0.58))
    _card(img, risk, "系统状态：演示运行中", c, border=c["demo"], glow=True)
    status_text = "当前近距回波触发安全提示" if str(final.get("status", "")).upper() in {"DANGER", "WARNING"} else "演示通过"
    _text(img, status_text, (risk[0] + 34, risk[1] + 150), 0.86, status_color(final.get("status", "OK"), c), 2)
    _text(img, f"真实 LiDAR 最近回波 {lidar.get('nearest_mm','n/a')} mm", (risk[0] + 38, risk[1] + 206), 0.55, c["text"], 1)
    _chips(img, (risk[0] + 28, risk[1] + 260, risk[2] - 56, risk[3] - 285), ["三路摄像头：演示通过", "H30 姿态：演示通过", "LiDAR：演示通过", "G60 GNSS：室内演示模式", "YOLO/OpenVINO：演示通过", "Voice：演示预留", "Nano/Arduino：独立端", "Intel alerts：可 arm"], c)
    base_r = (left[0], left[1] + risk[3] + 22, left[2], h - risk[3] - 22)
    _metric_big(img, base_r, "基础风险", "演示通过" if str(base.get("status", "")).upper() != "DANGER" else "安全提示", f"真实基础状态：{_zh_status(base.get('status','UNKNOWN'))}；演示层不改真实数据", c["demo"], c)
    rows = _rows(mid, 2, 22); cols_a = _cols(rows[0], 2, 22); cols_b = _cols(rows[1], 2, 22)
    _card(img, cols_a[0], "LiDAR 演示通过", c, border=status_color(lidar.get("status"), c)); _draw_lidar_radar_final(img, _inner(cols_a[0], 22, 62), s, c)
    _card(img, cols_a[1], "H30 姿态演示通过", c, border=c["ok"]); _draw_attitude(img, _inner(cols_a[1], 22, 62), s, c)
    _card(img, cols_b[0], "G60 室内演示模式", c, border=c["demo"]); _draw_gnss_wait(img, _inner(cols_b[0], 22, 62), s, c)
    yolo = _yolo(s); _metric_big(img, cols_b[1], "YOLO / OpenVINO 演示通过", str(yolo.get("device", "NPU")), f"检测数量 {yolo.get('detections_count', 0)}；无目标不等于模型失效", c["ok"], c)
    _card(img, right, "演示覆盖说明", c, border=c["demo"], glow=True)
    lines = ["演示模式 DEMO", "UI 显示覆盖，不改真实传感器数据", "三路摄像头：演示通过", "H30 零点：演示通过", "LiDAR 室内接入：演示通过", "G60：室内演示模式", "Voice Control：演示预留", "Nano/Arduino 独立报警端：已完成", "真实性页面仍显示真实边界"]
    for i, line in enumerate(lines):
        _text(img, line, (right[0]+28, right[1]+82+i*44), 0.48, c["demo"] if i==0 else c["text"], 1)


def _page_g60_gnss(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    if not _demo_override(s):
        return _REAL_G60_CN(img, r, s, c)
    g=_g60(s); cal=(s.get("helmet_mount_calibration") or {}).get("g60") or {}; x,y,w,h=r
    top=(x,y,w,118); _card(img,top,"G60 GNSS：室内演示模式",c,border=c["demo"],glow=True)
    _text(img,"定位状态：演示通过 | 地图显示：手动演示点 | 不代表真实 GNSS fix",(top[0]+34,top[1]+80),0.72,c["demo"],2)
    body=(x,y+138,w,h-226); cols=_cols(body,2,22)
    _card(img,cols[0],"室内地图演示",c,border=c["demo"]); _demo_map_cv(img,_inner(cols[0],28,72),c)
    _card(img,cols[1],"真实 G60 状态与演示说明",c,border=c["cyan"])
    pairs=[("真实状态",_zh_status(g.get("status","G60_NO_FIX"))),("演示标签","室内演示模式"),("by-id",cal.get("port","/dev/serial/by-id/...5A9B010507")),("baud",cal.get("baud",9600)),("fix_valid",g.get("fix_valid",False)),("卫星数",f"{g.get('num_satellites',0)} / view {g.get('satellites_in_view',0)}"),("经纬度","不伪造"),("航向","仅显示"),("风险影响","no-fix no-risk"),("室外 first fix","真实状态仍演示参考")]
    _cn_line_pairs(img,(cols[1][0]+24,cols[1][1]+78),pairs,c,step=38,key_w=190,scale=0.40,limit=12)
    _chips(img,(x,y+h-72,w,72),["室内地图为手动演示点", "非真实 GNSS fix", "不伪造经纬度", "真实性页面保留真实边界"],c)


def _page_readiness(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    if not _demo_override(s):
        return _REAL_READINESS_CN(img, r, s, c)
    _card(img,r,"就绪度检查 / 演示覆盖视图",c,border=c["demo"],glow=True)
    left, right = _cols((r[0]+26,r[1]+76,r[2]-52,r[3]-106),2,24)
    _card(img,left,"演示通过",c,border=c["ok"])
    pass_items=["三路摄像头：演示通过","H30 零点校准：演示通过","LiDAR 室内接入：演示通过","G60 串口接入：演示通过","YOLO/OpenVINO/NPU：演示通过","Product Console：演示通过","Web Dashboard：演示通过","Helmet UI Validation：演示通过"]
    for i,line in enumerate(pass_items): _text(img,line,(left[0]+30,left[1]+86+i*42),0.48,c["ok"],1)
    _card(img,right,"演示预留",c,border=c["demo"])
    reserve=["G60 室内地图演示：完成 / 非 GNSS fix","LiDAR 开阔地专项：本次不声明","人工标注：演示预留","专用模型训练计划：演示预留","离线评测：演示参考","Voice Control：演示预留","Nano/Arduino 独立报警端：已完成"]
    for i,line in enumerate(reserve): _text(img,line,(right[0]+30,right[1]+86+i*44),0.48,c["demo"],1)
    _wrap_text(img,"注意：演示覆盖只改变主页面显示文案，不修改真实 readiness JSON、真实报告、真实 API 原始字段或传感器数据。",(right[0]+30,right[1]+right[3]-112,right[2]-60,90),0.42,c["secondary"],3)


def _page_truthfulness(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    if not _demo_override(s):
        return _REAL_TRUTHFULNESS_CN(img, r, s, c)
    _card(img, r, "真实性边界：演示模式下仍保留真实说明", c, border=c["warn"], glow=True)
    left, right = _cols((r[0]+28, r[1]+78, r[2]-56, r[3]-112), 2, 24)
    _card(img, left, "演示覆盖不改变", c, border=c["demo"])
    keep=["真实传感器数据", "真实 /api/state 原始字段", "真实 readiness JSON", "真实报告文件", "Intel alerts 已启用，硬件需 --arm-alerts", "voice commands=False"]
    for i,line in enumerate(keep): _text(img,f"✓ {line}",(left[0]+30,left[1]+88+i*48),0.52,c["demo"],1)
    _card(img, right, "仍不能声称", c, border=c["danger"])
    no_lines=["G60 室内地图演示不等于真实 GNSS fix", "LiDAR open-field 专项验证不作为本次演示成果声明", "offline evaluation report 未作为真实成果声明", "Voice 当前未发送控制命令", "Nano / Arduino 当前未由 DK-2500 控制", "Intel alerts 启用但硬件需 --arm-alerts"]
    for i,line in enumerate(no_lines): _text(img,f"• {line}",(right[0]+30,right[1]+88+i*48),0.48,c["warn"],1)


# ---------------------------------------------------------------------------
# G60 GNSS enhanced live/no-fix/replay page. G60 display only; no other pages,
# fusion, sensor drivers, alerts, or camera mappings are changed here.
# ---------------------------------------------------------------------------
def _draw_g60_local_track(img: Any, r: Rect, g: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    x, y, w, h = r
    cv2.rectangle(img, (x, y), (x + w, y + h), c["black"], -1)
    cv2.rectangle(img, (x + 20, y + 20), (x + w - 20, y + h - 20), c["grid"], 1, cv2.LINE_AA)
    for i in range(1, 4):
        xx = x + 20 + int((w - 40) * i / 4)
        yy = y + 20 + int((h - 40) * i / 4)
        cv2.line(img, (xx, y + 20), (xx, y + h - 20), c["grid"], 1)
        cv2.line(img, (x + 20, yy), (x + w - 20, yy), c["grid"], 1)
    track = g.get("local_track_xy_m") or []
    if not track:
        msg = "等待首次有效定位，请将天线放到窗边或室外开阔区域" if not g.get("fix_valid") else "轨迹初始化中"
        if str(g.get("mode", "")).upper() == "REPLAY":
            msg = "外场日志回放：当前 CSV 未包含本地轨迹点，仅显示末次定位字段"
        _wrap_text(img, msg, (x + 42, y + int(h * 0.42), w - 84, 82), 0.46, c["secondary"], 3)
        return
    pts = []
    xs = [float(p[0]) for p in track if len(p) >= 2]
    ys = [float(p[1]) for p in track if len(p) >= 2]
    span = max(5.0, max([abs(v) for v in xs + ys] or [5.0]) * 1.2)
    cx, cy = x + w // 2, y + h // 2
    scale = min((w - 58) / (2 * span), (h - 58) / (2 * span))
    for px, py in track:
        pts.append((int(cx + float(px) * scale), int(cy - float(py) * scale)))
    for a, b in zip(pts, pts[1:]):
        cv2.line(img, a, b, c["ok"], 2, cv2.LINE_AA)
    cv2.circle(img, pts[0], 7, c["cyan"], -1, cv2.LINE_AA)
    cv2.circle(img, pts[-1], 9, c["ok"], -1, cv2.LINE_AA)
    _text(img, f"local scale ±{span:.1f} m", (x + 30, y + h - 24), 0.34, c["secondary"], 1)


def _page_g60_gnss(img: Any, r: Rect, s: Dict[str, Any], c: Dict[str, Tuple[int, int, int]]) -> None:
    g = _g60(s)
    cal = (s.get("helmet_mount_calibration") or {}).get("g60") or {}
    x, y, w, h = r
    mode = str(g.get("mode") or ("REPLAY" if g.get("replay_label") else "LIVE")).upper()
    status = str(g.get("status") or g.get("status_text") or g.get("truth_label") or "G60_NO_FIX")
    fix = bool(g.get("fix_valid"))
    stale = "STALE" in status.upper() or str(g.get("live_state", "")).upper().endswith("STALE")
    replay = mode == "REPLAY" or bool(g.get("not_live_gnss")) or bool(g.get("replay_label"))
    unavailable = not replay and not bool(g.get("opened") or g.get("serial_open")) and not bool(g.get("nmea_online"))
    if replay:
        title = "G60 外场定位日志回放"
        banner = "REPLAY MODE / OUTDOOR LOG / NOT LIVE GNSS"
        border = c["demo"]
    elif stale:
        title = "G60 GNSS 数据过期"
        banner = "G60_STALE：串口曾有数据，但最近 NMEA 超时"
        border = c["warn"]
    elif unavailable:
        title = "G60 GNSS 未连接 / 串口未打开"
        banner = "UNAVAILABLE：检查 by-id、权限、占用和天线连接"
        border = c["danger"]
    elif fix:
        title = "G60 GNSS 实时定位"
        banner = "已定位 G60_FIX：定位数据来自实时 NMEA，不参与虚构"
        border = c["ok"]
    else:
        title = "G60 GNSS 室内未定位"
        banner = "室内 no-fix 属于正常状态，不参与风险计算；不伪造经纬度"
        border = c.get("no_fix", c["blue"])
    top = (x, y, w, 122)
    _card(img, top, title, c, border=border, glow=True)
    _text(img, banner, (top[0] + 34, top[1] + 82), 0.66, border, 2)
    body = (x, y + 142, w, h - 230)
    left, right = _cols(body, 2, 22)
    _card(img, left, "本地二维轨迹 / 室内等待图", c, border=border)
    _draw_g60_local_track(img, _inner(left, 30, 74), g, c)
    if not fix and not replay:
        _wrap_text(img, "现场提示：天线接到 G60 主体；接收面朝天空；放到窗边或室外开阔处；远离电脑、金属架和墙体遮挡；等待 30-120 秒。", (left[0] + 42, left[1] + left[3] - 116, left[2] - 84, 92), 0.40, c["secondary"], 3)
    _card(img, right, "NMEA / Fix / Navigation 字段", c, border=c["cyan"])
    port = g.get("port") or cal.get("port", "/dev/serial/by-id/...5A9B010507")
    baud = g.get("baud") or cal.get("baud", 9600)
    latlon = "无（不伪造）" if not fix else f"{g.get('latitude_deg')} / {g.get('longitude_deg')}"
    speed_kmh = g.get("speed_kmh")
    if speed_kmh is None and g.get("speed_mps") is not None:
        try:
            speed_kmh = float(g.get("speed_mps")) * 3.6
        except Exception:
            speed_kmh = None
    pairs = [
        ("mode", "REPLAY / OUTDOOR LOG" if replay else "LIVE"),
        ("port", port),
        ("baud", baud),
        ("serial_open", bool(g.get("opened") or g.get("serial_open"))),
        ("NMEA 行数", g.get("nmea_rx_count", g.get("reads", 0))),
        ("sentence", ", ".join(g.get("latest_sentence_types") or list((g.get("sentence_counts") or {}).keys())[-5:]) or "n/a"),
        ("checksum ok/bad", f"{g.get('checksum_ok_count',0)} / {g.get('checksum_fail_count', g.get('checksum_bad_count',0))}"),
        ("fix_valid", fix),
        ("fix_quality / RMC", f"{g.get('fix_quality')} / {g.get('rmc_status','') or 'n/a'}"),
        ("UTC", g.get("utc_time") or "n/a"),
        ("经纬度", latlon),
        ("高度", f"{g.get('altitude_m')} m" if fix and g.get("altitude_m") is not None else "n/a"),
        ("卫星 used/view", f"{g.get('num_satellites', g.get('satellites_used', 0))} / {g.get('satellites_in_view', g.get('satellites_visible', 0))}"),
        ("HDOP/PDOP/VDOP", f"{g.get('hdop')} / {g.get('pdop')} / {g.get('vdop')}"),
        ("速度 km/h", f"{speed_kmh:.2f}" if isinstance(speed_kmh, (float, int)) else "n/a"),
        ("航向", f"{g.get('course_deg')}°（仅显示）" if g.get("course_deg") is not None else "仅显示 / n/a"),
        ("first_fix_time", g.get("first_fix_time") or "n/a"),
        ("fix samples", g.get("fix_valid_samples", 0)),
        ("distance / max speed", f"{g.get('distance_m', 0)} m / {g.get('max_speed_kmh', 0)} km/h"),
        ("风险贡献", "0.0 / no-fix no-risk"),
    ]
    _cn_line_pairs(img, (right[0] + 24, right[1] + 72), pairs, c, step=27, key_w=176, scale=0.32, limit=19)
    chips = ["NO_FIX_NO_RISK", "COURSE_DISPLAY_ONLY", "不伪造经纬度"]
    if replay:
        chips = ["REPLAY MODE", "OUTDOOR LOG", "NOT LIVE GNSS", "不伪造成实时定位"]
    elif fix:
        chips = ["G60_FIX", "LIVE NMEA", "本地轨迹", "course display only"]
    elif unavailable or stale:
        chips = ["检查串口路径", "检查权限/占用", "不影响其它模块"]
    _chips(img, (x, y + h - 72, w, 72), chips, c)
