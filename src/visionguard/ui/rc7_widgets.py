from __future__ import annotations

import math
from pathlib import Path
from typing import Any

try:
    import cv2
    import numpy as np
except Exception:  # pragma: no cover
    cv2 = None
    np = None

from .rc7_theme import FONTS, status_color


def safe_text(value: Any, default: str = "n/a", precision: int | None = 1) -> str:
    if value is None or value == "":
        return default
    try:
        if isinstance(value, bool):
            return str(value)
        f = float(value)
        if math.isnan(f):
            return default
        if precision is None:
            return str(value)
        return f"{f:.{precision}f}"
    except Exception:
        return str(value)


def truncate_middle(text: Any, max_chars: int = 42) -> str:
    s = safe_text(text, precision=None)
    s = s.replace("/home/su/桌面/visionguard/", "")
    s = s.replace("/home/su/", "~/")
    if len(s) <= max_chars:
        return s
    keep = max(4, (max_chars - 3) // 2)
    return s[:keep] + "..." + s[-keep:]


def compact_path(text: Any, max_chars: int = 42) -> str:
    s = safe_text(text, precision=None)
    if not s or s == "n/a":
        return "n/a"
    if "/recordings/" in s:
        idx = s.find("recordings/")
        s = s[idx:]
    elif "/reports/" in s:
        idx = s.find("reports/")
        s = s[idx:]
    elif "/dev/serial/by-id/" in s:
        s = "..." + s.split("/dev/serial/by-id/", 1)[1]
    elif s.startswith("/home/"):
        s = Path(s).name
    return truncate_middle(s, max_chars)


def wrap_text_in_box(text: Any, max_chars: int) -> list[str]:
    raw = safe_text(text, precision=None)
    words = raw.split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = ""
    for word in words:
        if len(word) > max_chars:
            word = truncate_middle(word, max_chars)
        if not cur:
            cur = word
        elif len(cur) + 1 + len(word) <= max_chars:
            cur += " " + word
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_header(canvas: Any, title: str, page: str, elapsed_s: float, base: str, final: str, record: str, mode: str, colors: dict[str, tuple[int, int, int]]) -> None:
    if cv2 is None:
        return
    h, w = canvas.shape[:2]
    header_h = 76
    cv2.rectangle(canvas, (0, 0), (w, header_h), colors["panel2"], -1)
    cv2.rectangle(canvas, (0, header_h - 2), (w, header_h), colors["border"], -1)
    mode_color = colors["replay"] if str(mode).lower() == "replay" else colors["info"]

    # Left brand block.
    cv2.putText(canvas, "VisionGuard RC7", (18, 30), cv2.FONT_HERSHEY_DUPLEX, 0.78, colors["text"], 2, cv2.LINE_AA)
    cv2.putText(canvas, "Multi-View Console", (20, 56), cv2.FONT_HERSHEY_SIMPLEX, 0.42, colors["muted"], 1, cv2.LINE_AA)

    # Center page block, kept away from brand and right status area.
    page_text = str(page or "overview").upper()
    text_size = cv2.getTextSize(page_text, cv2.FONT_HERSHEY_DUPLEX, 0.92, 2)[0]
    px = max(330, min((w - text_size[0]) // 2, w - 650))
    cv2.putText(canvas, page_text, (px, 32), cv2.FONT_HERSHEY_DUPLEX, 0.92, colors["text"], 2, cv2.LINE_AA)
    cv2.putText(canvas, f"{mode.upper()}  |  elapsed {elapsed_s:5.1f}s", (px + 2, 57), cv2.FONT_HERSHEY_SIMPLEX, 0.42, mode_color, 1, cv2.LINE_AA)

    # Right status cluster. FINAL is intentionally larger than BASE.
    cluster_x = max(780, w - 484)
    draw_status_pill(canvas, cluster_x, 18, 126, 28, f"BASE {base}", status_color(base, colors), colors, font_scale=0.40)
    draw_status_pill(canvas, cluster_x + 136, 12, 176, 40, f"FINAL {final}", status_color(final, colors), colors, font_scale=0.58, thickness=2)
    rec_color = colors["record"] if record != "REC OFF" else colors["off"]
    draw_status_pill(canvas, cluster_x + 322, 18, 92, 28, record, rec_color, colors, font_scale=0.38)
    cv2.circle(canvas, (cluster_x + 334, 32), 5, rec_color, -1)


def draw_footer(canvas: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    if cv2 is None:
        return
    h, w = canvas.shape[:2]
    cv2.rectangle(canvas, (0, h - 40), (w, h), colors["panel2"], -1)
    cv2.rectangle(canvas, (0, h - 40), (w, h - 38), colors["border"], -1)
    labels = ["1 Overview", "2 Cameras", "3 LiDAR", "4 H30", "5 G60", "6 Fusion", "7 Rec", "8 Health"]
    x = 16
    y = h - 31
    widths = [98, 98, 82, 68, 68, 84, 68, 82]
    for label, tw in zip(labels, widths):
        draw_status_pill(canvas, x, y, tw, 24, label, colors["panel_alt"], colors, font_scale=0.36, text_color=colors["muted"])
        x += tw + 8
    help_text = "Tab Next | b Back | q Exit"
    cv2.putText(canvas, help_text, (max(x + 20, w - 280), h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, colors["muted"], 1, cv2.LINE_AA)


def draw_card(canvas: Any, rect: tuple[int, int, int, int], title: str, lines: list[str], colors: dict[str, tuple[int, int, int]], accent: tuple[int, int, int] | None = None) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    accent = accent or colors["border"]
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["panel"], -1)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), accent, 2)
    cv2.rectangle(canvas, (x, y), (x + w, y + 38), colors["panel_alt"], -1)
    cv2.putText(canvas, title[:42], (x + 12, y + 25), cv2.FONT_HERSHEY_DUPLEX, FONTS["section"], accent, 1, cv2.LINE_AA)
    yy = y + 60
    max_chars = max(18, int((w - 24) / 8))
    for line in lines:
        for wrapped in wrap_text_in_box(line, max_chars):
            cv2.putText(canvas, wrapped, (x + 12, yy), cv2.FONT_HERSHEY_SIMPLEX, FONTS["body"], colors["text"], 1, cv2.LINE_AA)
            yy += 22
            if yy > y + h - 10:
                return


def draw_section_title(canvas: Any, x: int, y: int, text: str, colors: dict[str, tuple[int, int, int]], color: tuple[int, int, int] | None = None) -> None:
    if cv2 is None:
        return
    cv2.putText(canvas, text[:44], (x, y), cv2.FONT_HERSHEY_DUPLEX, FONTS["section"], color or colors["text"], 1, cv2.LINE_AA)


def draw_status_pill(canvas: Any, x: int, y: int, w: int, h: int, text: str, color: tuple[int, int, int], colors: dict[str, tuple[int, int, int]], font_scale: float = 0.42, thickness: int = 1, text_color: tuple[int, int, int] | None = None) -> None:
    if cv2 is None:
        return
    cv2.rectangle(canvas, (x, y), (x + w, y + h), color, -1)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors.get("black", (0, 0, 0)), 1)
    txt_color = text_color if text_color is not None else colors.get("black", (0, 0, 0))
    cv2.putText(canvas, truncate_middle(text, max(6, w // 8)), (x + 8, y + int(h * 0.68)), cv2.FONT_HERSHEY_SIMPLEX, font_scale, txt_color, thickness, cv2.LINE_AA)


def draw_chip_list(canvas: Any, rect: tuple[int, int, int, int], chips: list[str], colors: dict[str, tuple[int, int, int]], title: str = "") -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    if title:
        cv2.putText(canvas, title, (x, y + 17), cv2.FONT_HERSHEY_SIMPLEX, 0.42, colors["muted"], 1, cv2.LINE_AA)
        y += 24
        h -= 24
    cx, cy = x, y
    for chip in chips or ["none"]:
        color = status_color(chip, colors)
        tw = min(w, max(86, len(chip) * 8 + 18))
        if cx + tw > x + w:
            cx = x
            cy += 28
        if cy + 24 > y + h:
            break
        draw_status_pill(canvas, cx, cy, tw, 22, chip, color, colors, font_scale=0.34)
        cx += tw + 8


def draw_big_metric(canvas: Any, rect: tuple[int, int, int, int], label: str, value: Any, unit: str, colors: dict[str, tuple[int, int, int]], color: tuple[int, int, int] | None = None, precision: int | None = 1) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    color = color or colors["text"]
    cv2.putText(canvas, label.upper(), (x, y + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.38, colors["muted"], 1, cv2.LINE_AA)
    txt = safe_text(value, precision=precision)
    cv2.putText(canvas, txt, (x, y + min(h - 14, 62)), cv2.FONT_HERSHEY_DUPLEX, 1.08, color, 2, cv2.LINE_AA)
    if unit:
        cv2.putText(canvas, unit, (x + min(w - 55, 110), y + min(h - 14, 62)), cv2.FONT_HERSHEY_SIMPLEX, 0.42, colors["muted"], 1, cv2.LINE_AA)


def draw_info_banner(canvas: Any, rect: tuple[int, int, int, int], text: str, colors: dict[str, tuple[int, int, int]], color: tuple[int, int, int] | None = None) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    color = color or colors["info"]
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["panel_alt"], -1)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), color, 1)
    cv2.putText(canvas, truncate_middle(text, max(16, w // 8)), (x + 10, y + int(h * 0.65)), cv2.FONT_HERSHEY_SIMPLEX, 0.42, color, 1, cv2.LINE_AA)


def draw_progress_bar(canvas: Any, rect: tuple[int, int, int, int], value: float | None, colors: dict[str, tuple[int, int, int]], color: tuple[int, int, int] | None = None) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["panel2"], -1)
    try:
        v = max(0.0, min(1.0, float(value)))
    except Exception:
        v = 0.0
    cv2.rectangle(canvas, (x, y), (x + int(w * v), y + h), color or colors["ok"], -1)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["border"], 1)


def draw_quality_bar(canvas: Any, rect: tuple[int, int, int, int], label: str, value: Any, good_max: float, colors: dict[str, tuple[int, int, int]]) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    try:
        f = float(value)
        ratio = max(0.0, min(1.0, f / good_max)) if good_max > 0 else 0.0
        color = colors["ok"] if f <= good_max else colors["warn"]
        shown = f"{f:.1f}"
    except Exception:
        ratio = 0.0
        color = colors["off"]
        shown = "n/a"
    cv2.putText(canvas, label, (x, y + 13), cv2.FONT_HERSHEY_SIMPLEX, 0.34, colors["muted"], 1, cv2.LINE_AA)
    draw_progress_bar(canvas, (x + 70, y + 3, max(20, w - 120), max(8, h - 6)), ratio, colors, color)
    cv2.putText(canvas, shown, (x + w - 42, y + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.34, colors["text"], 1, cv2.LINE_AA)


def draw_camera_placeholder(canvas: Any, rect: tuple[int, int, int, int], name: str, device: str, colors: dict[str, tuple[int, int, int]], replay: bool = True) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["panel2"], -1)
    for i in range(1, 6):
        gx = x + i * w // 6
        gy = y + i * h // 6
        cv2.line(canvas, (gx, y + 12), (gx, y + h - 12), colors["line"], 1)
        cv2.line(canvas, (x + 12, gy), (x + w - 12, gy), colors["line"], 1)
    cv2.rectangle(canvas, (x + 16, y + 20), (x + w - 16, y + h - 22), colors["border"], 2)
    cx, cy = x + w // 2, y + h // 2
    cv2.rectangle(canvas, (cx - 60, cy - 36), (cx + 60, cy + 36), colors["line"], 2)
    cv2.rectangle(canvas, (cx - 30, cy - 54), (cx + 30, cy - 36), colors["line"], 2)
    cv2.circle(canvas, (cx, cy), 24, colors["muted"], 2)
    cv2.circle(canvas, (cx, cy), 8, colors["muted"], 1)
    status = "NO VIDEO FRAME IN REPLAY" if replay else "CAMERA WAITING"
    detail = "Replay CSV stores sensor summary only" if replay else "Waiting for frame"
    cv2.putText(canvas, name.upper(), (x + 20, y + 28), cv2.FONT_HERSHEY_DUPLEX, 0.56, colors["text"], 1, cv2.LINE_AA)
    cv2.putText(canvas, status, (x + 26, y + h - 62), cv2.FONT_HERSHEY_DUPLEX, 0.56, colors["info"], 1, cv2.LINE_AA)
    cv2.putText(canvas, detail, (x + 26, y + h - 38), cv2.FONT_HERSHEY_SIMPLEX, 0.40, colors["muted"], 1, cv2.LINE_AA)
    cv2.putText(canvas, truncate_middle(device, max(18, w // 10)), (x + 26, y + h - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.36, colors["muted"], 1, cv2.LINE_AA)


def draw_frame_panel(canvas: Any, rect: tuple[int, int, int, int], frame: Any, name: str, device: str, fps: float, colors: dict[str, tuple[int, int, int]], replay: bool = False) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    if frame is None:
        draw_camera_placeholder(canvas, rect, name, device, colors, replay=replay)
        return
    try:
        img = cv2.resize(frame, (w, h))
        canvas[y:y+h, x:x+w] = img
    except Exception:
        draw_camera_placeholder(canvas, rect, name, device, colors, replay=replay)
        return
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["border"], 2)
    cv2.rectangle(canvas, (x, y), (x + w, y + 34), colors["panel2"], -1)
    cv2.putText(canvas, f"{name.upper()}  {truncate_middle(device, 24)}  {fps:.1f} FPS", (x + 10, y + 23), cv2.FONT_HERSHEY_SIMPLEX, 0.45, colors["text"], 1, cv2.LINE_AA)


def draw_line_chart(canvas: Any, rect: tuple[int, int, int, int], values: list[float | None], colors: dict[str, tuple[int, int, int]], label: str = "", color: tuple[int, int, int] | None = None) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["panel2"], -1)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["line"], 1)
    vals = [float(v) for v in values if v is not None]
    if len(vals) < 2:
        cv2.putText(canvas, f"{label} history building...", (x + 10, y + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.42, colors["muted"], 1, cv2.LINE_AA)
        return
    mn, mx = min(vals), max(vals)
    span = max(1e-6, mx - mn)
    series = vals[-max(2, w // 3):]
    pts = []
    for i, v in enumerate(series):
        px = x + 8 + int(i * (w - 16) / max(1, len(series) - 1))
        py = y + h - 8 - int((v - mn) / span * (h - 34))
        pts.append((px, py))
    for a, b in zip(pts, pts[1:]):
        cv2.line(canvas, a, b, color or colors["cyan"], 2)
    cv2.putText(canvas, f"{label}  min={mn:.1f} max={mx:.1f}", (x + 10, y + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.38, colors["muted"], 1, cv2.LINE_AA)


def draw_multi_line_chart(canvas: Any, rect: tuple[int, int, int, int], series: list[tuple[str, list[float | None], tuple[int, int, int]]], colors: dict[str, tuple[int, int, int]]) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["panel2"], -1)
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["line"], 1)
    all_vals = [float(v) for _, vals, _ in series for v in vals if v is not None]
    if len(all_vals) < 2:
        cv2.putText(canvas, "history building...", (x + 12, y + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.45, colors["muted"], 1, cv2.LINE_AA)
        return
    mn, mx = min(all_vals), max(all_vals)
    span = max(1e-6, mx - mn)
    for idx, (label, vals, color) in enumerate(series):
        cleaned = [float(v) for v in vals if v is not None][-max(2, w // 3):]
        pts = []
        for i, v in enumerate(cleaned):
            px = x + 8 + int(i * (w - 16) / max(1, len(cleaned) - 1))
            py = y + h - 10 - int((v - mn) / span * (h - 42))
            pts.append((px, py))
        for a, b in zip(pts, pts[1:]):
            cv2.line(canvas, a, b, color, 3)
        cv2.putText(canvas, label, (x + 10 + idx * 82, y + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.36, color, 1, cv2.LINE_AA)


def draw_lidar_sector_radar(canvas: Any, rect: tuple[int, int, int, int], points: list[Any], summary: dict[str, Any], colors: dict[str, tuple[int, int, int]]) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["panel2"], -1)
    cx, cy = x + w // 2, y + h // 2 + 4
    radius = max(40, min(w, h) // 2 - 30)
    for frac, label in [(0.1, "0.5m"), (0.2, "1m"), (0.4, "2m"), (1.0, "5m")]:
        r = int(radius * frac)
        cv2.circle(canvas, (cx, cy), r, colors["line"], 1)
        cv2.putText(canvas, label, (cx + r + 5, cy - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.34, colors["muted"], 1, cv2.LINE_AA)
    cv2.line(canvas, (cx, cy - radius), (cx, cy + radius), colors["line"], 1)
    cv2.line(canvas, (cx - radius, cy), (cx + radius, cy), colors["line"], 1)
    for label, px, py in [("FRONT", cx - 28, cy - radius - 9), ("BACK", cx - 22, cy + radius + 18), ("LEFT", cx - radius - 50, cy + 5), ("RIGHT", cx + radius + 10, cy + 5)]:
        cv2.putText(canvas, label, (px, py), cv2.FONT_HERSHEY_DUPLEX, 0.42, colors["text"], 1, cv2.LINE_AA)
    any_points = False
    closest = None
    for p in points[-1800:]:
        dist = getattr(p, "distance_m", None)
        ang = getattr(p, "angle_deg", None)
        if dist is None or ang is None or dist <= 0:
            continue
        any_points = True
        if closest is None or dist < closest[0]:
            closest = (float(dist), float(ang))
        rr = min(radius, int(radius * min(5.0, float(dist)) / 5.0))
        rad = math.radians(float(ang) - 90.0)
        px = cx + int(math.cos(rad) * rr)
        py = cy + int(math.sin(rad) * rr)
        color = colors["danger"] if dist < 0.5 else colors["warn"] if dist < 1.0 else colors["ok"]
        cv2.circle(canvas, (px, py), 2, color, -1)
    if not any_points:
        # Replay CSV contains sector summary but not full point cloud. Draw sector spokes.
        sector_data = [("front_mm", -90), ("right_mm", 0), ("back_mm", 90), ("left_mm", 180)]
        for key, deg in sector_data:
            val = _to_float(summary.get(key))
            if val is None:
                continue
            dist_m = max(0.05, min(5.0, val / 1000.0))
            rr = min(radius, int(radius * dist_m / 5.0))
            rad = math.radians(deg)
            px = cx + int(math.cos(rad) * rr)
            py = cy + int(math.sin(rad) * rr)
            color = colors["danger"] if val < 500 else colors["warn"] if val < 1000 else colors["ok"]
            cv2.line(canvas, (cx, cy), (px, py), color, 2)
            cv2.circle(canvas, (px, py), 7, color, -1)
    nearest = _to_float(summary.get("nearest_mm"))
    if closest is not None:
        dist, ang = closest
        rr = min(radius, int(radius * min(5.0, dist) / 5.0))
        rad = math.radians(ang - 90.0)
        px = cx + int(math.cos(rad) * rr)
        py = cy + int(math.sin(rad) * rr)
        cv2.circle(canvas, (px, py), 13, colors["danger"], 2)
    elif nearest is not None:
        cv2.circle(canvas, (cx, cy - int(radius * min(5.0, nearest / 1000.0) / 5.0)), 13, colors["danger"], 2)
    cv2.putText(canvas, f"NEAREST {safe_text(nearest, precision=0)} mm", (x + 16, y + h - 18), cv2.FONT_HERSHEY_DUPLEX, 0.58, colors["danger"] if nearest and nearest < 500 else colors["text"], 1, cv2.LINE_AA)


def draw_radar_polar(canvas: Any, rect: tuple[int, int, int, int], points: list[Any], summary: dict[str, Any], colors: dict[str, tuple[int, int, int]]) -> None:
    draw_lidar_sector_radar(canvas, rect, points, summary, colors)


def draw_compass_ring(canvas: Any, rect: tuple[int, int, int, int], yaw: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["panel2"], -1)
    cx, cy = x + w // 2, y + h // 2
    r = min(w, h) // 2 - 24
    cv2.circle(canvas, (cx, cy), r, colors["line"], 2)
    for label, dx, dy in [("N", 0, -r + 18), ("E", r - 18, 5), ("S", 0, r - 8), ("W", -r + 15, 5)]:
        cv2.putText(canvas, label, (cx + dx - 7, cy + dy), cv2.FONT_HERSHEY_DUPLEX, 0.5, colors["muted"], 1, cv2.LINE_AA)
    try:
        angle = float(yaw)
        rad = math.radians(angle - 90.0)
        cv2.line(canvas, (cx, cy), (cx + int(math.cos(rad) * (r - 12)), cy + int(math.sin(rad) * (r - 12))), colors["display"], 3)
        cv2.putText(canvas, f"{angle:.1f} deg", (cx - 45, cy + r + 20), cv2.FONT_HERSHEY_DUPLEX, 0.58, colors["text"], 1, cv2.LINE_AA)
    except Exception:
        cv2.putText(canvas, "n/a", (cx - 18, cy), cv2.FONT_HERSHEY_SIMPLEX, 0.52, colors["muted"], 1, cv2.LINE_AA)
    draw_status_pill(canvas, x + 12, y + h - 32, min(w - 24, 170), 24, "YAW DISPLAY ONLY", colors["display"], colors, font_scale=0.34)


def draw_compass(canvas: Any, rect: tuple[int, int, int, int], yaw: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    draw_compass_ring(canvas, rect, yaw, colors)


def draw_attitude_horizon(canvas: Any, rect: tuple[int, int, int, int], pitch: Any, roll: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    roi = canvas[y:y+h, x:x+w]
    if roi.size == 0:
        return
    roi[:] = colors["panel2"]
    cx, cy = w // 2, h // 2
    try:
        p = float(pitch or 0.0)
        r = math.radians(float(roll or 0.0))
    except Exception:
        p, r = 0.0, 0.0
    offset = int(max(-h // 3, min(h // 3, p / 45.0 * (h // 3))))
    # Draw a clipped horizon strictly inside the ROI, so it cannot cross cards.
    length = max(w, h)
    dx = int(math.cos(r) * length)
    dy = int(math.sin(r) * length)
    p1 = (cx - dx, cy + offset - dy)
    p2 = (cx + dx, cy + offset + dy)
    cv2.line(roi, p1, p2, colors["warn"], 4, cv2.LINE_AA)
    for delta in (-54, -27, 27, 54):
        cv2.line(roi, (p1[0], p1[1] + delta), (p2[0], p2[1] + delta), colors["line"], 1, cv2.LINE_AA)
    radius = min(w, h) // 2 - 18
    cv2.circle(roi, (cx, cy), radius, colors["border"], 2, cv2.LINE_AA)
    cv2.line(roi, (cx - 42, cy), (cx + 42, cy), colors["text"], 2, cv2.LINE_AA)
    cv2.line(roi, (cx, cy - 10), (cx, cy + 10), colors["text"], 1, cv2.LINE_AA)
    cv2.circle(roi, (cx, cy), 4, colors["text"], -1, cv2.LINE_AA)
    draw_big_metric(roi, (16, 18, 122, 72), "Pitch", pitch, "deg", colors, colors["text"])
    draw_big_metric(roi, (max(16, w - 150), 18, 134, 72), "Roll", roll, "deg", colors, colors["text"])
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["border"], 1)


def draw_local_track_grid(canvas: Any, rect: tuple[int, int, int, int], track: list[tuple[float, float]], colors: dict[str, tuple[int, int, int]], fix_valid: bool = False) -> None:
    if cv2 is None:
        return
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w, y + h), colors["panel2"], -1)
    for i in range(1, 5):
        gx = x + i * w // 5
        gy = y + i * h // 5
        cv2.line(canvas, (gx, y + 8), (gx, y + h - 8), colors["line"], 1)
        cv2.line(canvas, (x + 8, gy), (x + w - 8, gy), colors["line"], 1)
    if len(track) < 2:
        cx, cy = x + w // 2, y + h // 2
        cv2.circle(canvas, (cx, cy), 22, colors["no_fix"], 2)
        cv2.line(canvas, (cx, cy - 34), (cx, cy + 34), colors["no_fix"], 1)
        cv2.line(canvas, (cx - 34, cy), (cx + 34, cy), colors["no_fix"], 1)
        msg = "Waiting for first fix" if not fix_valid else "Track initializing"
        cv2.putText(canvas, msg, (x + 18, y + 32), cv2.FONT_HERSHEY_DUPLEX, 0.55, colors["no_fix"], 1, cv2.LINE_AA)
        cv2.putText(canvas, "ORIGIN: waiting", (x + 18, y + h - 42), cv2.FONT_HERSHEY_SIMPLEX, 0.42, colors["muted"], 1, cv2.LINE_AA)
        cv2.putText(canvas, "TRACK: unavailable until first fix", (x + 18, y + h - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.42, colors["muted"], 1, cv2.LINE_AA)
        return
    xs = [p[0] for p in track]
    ys = [p[1] for p in track]
    cxm, cym = sum(xs) / len(xs), sum(ys) / len(ys)
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1.0)
    pts = []
    for ex, ny in track:
        px = x + w // 2 + int((ex - cxm) / span * (w - 40))
        py = y + h // 2 - int((ny - cym) / span * (h - 40))
        pts.append((px, py))
    for a, b in zip(pts, pts[1:]):
        cv2.line(canvas, a, b, colors["ok"], 2)
    cv2.circle(canvas, pts[-1], 5, colors["record"], -1)
    cv2.putText(canvas, "ORIGIN: first fix", (x + 18, y + h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.42, colors["muted"], 1, cv2.LINE_AA)


def draw_local_track(canvas: Any, rect: tuple[int, int, int, int], track: list[tuple[float, float]], colors: dict[str, tuple[int, int, int]]) -> None:
    draw_local_track_grid(canvas, rect, track, colors, fix_valid=bool(track))


def draw_flow_node(canvas: Any, rect: tuple[int, int, int, int], title: str, status: str, score: Any, note: str, colors: dict[str, tuple[int, int, int]], active: bool = True) -> None:
    accent = status_color(status, colors) if active else colors["off"]
    draw_card(canvas, rect, title, [], colors, accent)
    x, y, w, h = rect
    draw_status_pill(canvas, x + 12, y + 48, min(w - 24, 150), 28, status, accent, colors, font_scale=0.42)
    cv2.putText(canvas, f"score {safe_text(score, precision=2)}", (x + 14, y + 98), cv2.FONT_HERSHEY_DUPLEX, 0.58, colors["text"], 1, cv2.LINE_AA)
    for i, line in enumerate(wrap_text_in_box(note, max(16, w // 9))[:3]):
        cv2.putText(canvas, line, (x + 14, y + 128 + i * 20), cv2.FONT_HERSHEY_SIMPLEX, 0.38, colors["muted"], 1, cv2.LINE_AA)


def draw_arrow(canvas: Any, start: tuple[int, int], end: tuple[int, int], colors: dict[str, tuple[int, int, int]], color: tuple[int, int, int] | None = None) -> None:
    if cv2 is None:
        return
    color = color or colors["border"]
    cv2.arrowedLine(canvas, start, end, color, 2, tipLength=0.18)


def _to_float(value: Any) -> float | None:
    try:
        if value in (None, ""):
            return None
        return float(value)
    except Exception:
        return None
