from __future__ import annotations

from pathlib import Path
from typing import Any

try:
    import cv2
except Exception:  # pragma: no cover
    cv2 = None

from .rc7_layout import content_rect, grid, inset, split_cols, split_rows
from .rc7_theme import status_color
from .rc7_widgets import (
    compact_path,
    draw_arrow,
    draw_attitude_horizon,
    draw_big_metric,
    draw_camera_placeholder,
    draw_card,
    draw_chip_list,
    draw_compass_ring,
    draw_flow_node,
    draw_frame_panel,
    draw_info_banner,
    draw_lidar_sector_radar,
    draw_local_track_grid,
    draw_multi_line_chart,
    draw_quality_bar,
    draw_status_pill,
    safe_text,
    truncate_middle,
)

PAGES = ["overview", "cameras", "lidar", "h30", "g60", "fusion", "recording", "health"]


def render_page(canvas: Any, state: Any, page: str, colors: dict[str, tuple[int, int, int]]) -> None:
    page = page if page in PAGES else "overview"
    {
        "overview": render_overview_page,
        "cameras": render_cameras_page,
        "lidar": render_lidar_page,
        "h30": render_h30_page,
        "g60": render_g60_page,
        "fusion": render_fusion_page,
        "recording": render_recording_page,
        "health": render_health_page,
    }[page](canvas, state, colors)


def render_overview_page(canvas: Any, state: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    rect = content_rect(state.window_width, state.window_height)
    top, bottom = split_rows(rect, [1.05, 1.0])
    risk_col, sensor_col = split_cols(top, [1.2, 1.8])
    accent = status_color(state.final_risk_status, colors)
    draw_card(canvas, risk_col, "FINAL RISK DECISION", [], colors, accent)
    x, y, w, h = risk_col
    draw_status_pill(canvas, x + 18, y + 50, min(w - 36, 230), 44, state.final_risk_status, accent, colors, font_scale=0.72, thickness=2)
    draw_big_metric(canvas, (x + 18, y + 105, 170, 82), "Final Score", state.final_risk_score, "", colors, accent, precision=2)
    draw_card(canvas, (x + 198, y + 105, max(80, w - 216), 82), "Reason", [_short_note(state.note), f"BASE {state.base_risk_status} score={state.base_risk_score:.2f}"], colors, colors["border"])
    chips = list(state.risk_sources or ["BASE_UNKNOWN"])
    chips += ["H30_YAW_DISPLAY_ONLY", "G60_COURSE_DISPLAY_ONLY", "G60_NO_FIX_NO_RISK", "ALERTS_OFF"]
    draw_chip_list(canvas, (x + 18, y + h - 72, w - 36, 60), chips, colors, "Risk sources and exclusions")

    s_cells = grid(sensor_col, 3, 2, gap=10)
    _sensor_tile(canvas, s_cells[0], "CAM", "Cameras", "OK" if state.cameras_enabled else "OFF", colors)
    _sensor_tile(canvas, s_cells[1], "RADAR", "LiDAR", state.lidar_status, colors)
    _sensor_tile(canvas, s_cells[2], "IMU", "H30", state.h30_status, colors)
    _sensor_tile(canvas, s_cells[3], "GNSS", "G60", state.g60_status, colors)
    _sensor_tile(canvas, s_cells[4], "AI", "YOLO", state.yolo_mode.upper(), colors)
    _sensor_tile(canvas, s_cells[5], "REC", "Recording", "REC ON" if state.record_enabled else "OFF", colors)

    b_cols = split_cols(bottom, [1.2, 1.0, 1.0])
    draw_card(canvas, b_cols[0], "LiDAR Mini Radar", [], colors, status_color(state.lidar_status, colors))
    draw_lidar_sector_radar(canvas, inset(b_cols[0], 10), state.lidar_points, state.lidar_summary, colors)
    draw_card(canvas, b_cols[1], "H30 Attitude", [], colors, colors["display"])
    draw_attitude_horizon(canvas, inset((b_cols[1][0], b_cols[1][1] + 38, b_cols[1][2], b_cols[1][3] - 38), 10), state.h30_pitch, state.h30_roll, colors)
    draw_card(canvas, b_cols[2], "G60 Local Map", [], colors, colors["no_fix"] if not state.g60_fix_valid else colors["ok"])
    draw_local_track_grid(canvas, inset((b_cols[2][0], b_cols[2][1] + 38, b_cols[2][2], b_cols[2][3] - 38), 10), state.g60_track, colors, state.g60_fix_valid)


def render_cameras_page(canvas: Any, state: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    rect = content_rect(state.window_width, state.window_height)
    left, right = split_cols(rect, [2.25, 0.95])
    top, bottom = split_rows(left, [1.35, 0.85])
    rear_left, rear_right = split_cols(bottom, [1, 1])
    frames = getattr(state, "camera_frames", {}) or {}
    replay = str(state.mode).lower() == "replay"
    draw_frame_panel(canvas, top, frames.get("front_main"), "FRONT_MAIN", state.front, state.camera_fps.get("front_main", 0.0), colors, replay=replay)
    draw_frame_panel(canvas, rear_left, frames.get("rear_left"), "REAR_LEFT", state.left, state.camera_fps.get("rear_left", 0.0), colors, replay=replay)
    draw_frame_panel(canvas, rear_right, frames.get("rear_right"), "REAR_RIGHT", state.right, state.camera_fps.get("rear_right", 0.0), colors, replay=replay)
    r_rows = split_rows(right, [0.8, 1.0, 0.8])
    yolo_status = state.yolo_mode.upper()
    draw_card(canvas, r_rows[0], "YOLO STATUS", [
        f"mode: {yolo_status}",
        f"device: {state.yolo_device}",
        f"detections: {state.yolo_detections_count}",
        f"fps: {state.yolo_fps}",
        "YOLO OFF is intentional" if state.yolo_mode == "off" else "YOLO display unchanged",
    ], colors, status_color(yolo_status, colors))
    draw_card(canvas, r_rows[1], "CAMERA LINKS", [
        f"front: {state.camera_open.get('front_main', 'REPLAY_PLACEHOLDER' if replay else False)}",
        f"left: {state.camera_open.get('rear_left', 'REPLAY_PLACEHOLDER' if replay else False)}",
        f"right: {state.camera_open.get('rear_right', 'REPLAY_PLACEHOLDER' if replay else False)}",
        f"resolution: {state.width}x{state.height}",
        "replay does not open cameras",
        "mapping unchanged",
    ], colors, colors["info"])
    draw_info_banner(canvas, r_rows[2], "Replay placeholders are normal when CSV does not include video frames.", colors, colors["info"])


def render_lidar_page(canvas: Any, state: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    rect = content_rect(state.window_width, state.window_height)
    radar, side = split_cols(rect, [1.75, 1.0])
    draw_card(canvas, radar, "360 DEGREE LIDAR RADAR", [], colors, status_color(state.lidar_status, colors))
    draw_lidar_sector_radar(canvas, inset((radar[0], radar[1] + 38, radar[2], radar[3] - 38), 12), state.lidar_points, state.lidar_summary, colors)
    rows = split_rows(side, [0.72, 1.0, 0.55])
    draw_card(canvas, rows[0], "LIDAR STATUS", [], colors, status_color(state.lidar_status, colors))
    x, y, w, h = rows[0]
    draw_status_pill(canvas, x + 16, y + 52, 150, 36, state.lidar_status, status_color(state.lidar_status, colors), colors, font_scale=0.58, thickness=2)
    draw_big_metric(canvas, (x + 18, y + 102, 180, 80), "Nearest", state.lidar_summary.get("nearest_mm"), "mm", colors, status_color(state.lidar_status, colors), precision=0)
    draw_card(canvas, rows[1], "SECTOR DISTANCES", [
        f"FRONT  {safe_text(state.lidar_summary.get('front_mm'), precision=0)} mm",
        f"LEFT   {safe_text(state.lidar_summary.get('left_mm'), precision=0)} mm",
        f"RIGHT  {safe_text(state.lidar_summary.get('right_mm'), precision=0)} mm",
        f"BACK   {safe_text(state.lidar_summary.get('back_mm'), precision=0)} mm",
        f"packets: {state.lidar_packets}",
        f"points: {state.lidar_points_total}",
        f"bytes: {state.lidar_bytes or 'n/a'}",
        f"base source: {'YES' if state.base_risk_status in ('DANGER','WARNING') else 'NO'}",
    ], colors, colors["border"])
    debug_lines = ["closest_angle_deg: n/a", "closest_sector: n/a", "near_point_count: n/a", "red_point_count: n/a"] if state.ui_mode != "compact" else []
    draw_card(canvas, rows[2], "INDOOR NOTE", ["Indoor close return may be bench/cable/environment."] + debug_lines, colors, colors["info"])


def render_h30_page(canvas: Any, state: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    rect = content_rect(state.window_width, state.window_height)
    top, bottom = split_rows(rect, [1.35, 0.8])
    horizon, compass, quality = split_cols(top, [1.25, 0.95, 1.0])
    draw_card(canvas, horizon, "ATTITUDE HORIZON", [], colors, colors["display"])
    draw_attitude_horizon(canvas, inset((horizon[0], horizon[1] + 38, horizon[2], horizon[3] - 38), 10), state.h30_pitch, state.h30_roll, colors)
    draw_card(canvas, compass, "YAW COMPASS", [], colors, colors["display"])
    draw_compass_ring(canvas, inset((compass[0], compass[1] + 38, compass[2], compass[3] - 38), 10), state.h30_yaw, colors)
    valid_rate = "n/a (replay)" if state.mode == "replay" and state.h30_status == "H30_OK" and (state.h30_valid_rate in (0, 0.0, None)) else f"{state.h30_valid_rate:.3f}"
    draw_card(canvas, quality, "H30 QUALITY", [
        f"status: {state.h30_status}",
        f"serial_opened: {state.h30_serial_opened}",
        f"valid_rate: {valid_rate}",
        f"accel_norm: {safe_text(state.h30_accel_norm)}",
        f"quat_norm: {safe_text(state.h30_quat_norm, precision=3)}",
        "checksum_fail: n/a",
    ], colors, status_color(state.h30_status, colors))
    left, right = split_cols(bottom, [1.0, 1.4])
    draw_card(canvas, left, "POSE RISK", [], colors, status_color(state.h30_pose_status, colors))
    x, y, w, h = left
    draw_status_pill(canvas, x + 16, y + 50, 150, 30, state.h30_pose_status, status_color(state.h30_pose_status, colors), colors)
    draw_big_metric(canvas, (x + 16, y + 88, 150, 68), "Pose Score", state.h30_pose_score, "", colors, status_color(state.h30_pose_status, colors), precision=2)
    draw_chip_list(canvas, (x + 16, y + h - 76, w - 32, 58), [f"H30_FUSION={state.h30_fusion_enabled}", "ALERT OFF", "YAW DISPLAY ONLY"], colors)
    draw_card(canvas, right, "PITCH / ROLL / YAW HISTORY", [], colors, colors["cyan"])
    draw_multi_line_chart(canvas, inset((right[0], right[1] + 38, right[2], right[3] - 38), 10), [
        ("pitch", state.h30_pitch_history, colors["warn"]),
        ("roll", state.h30_roll_history, colors["cyan"]),
        ("yaw", state.h30_yaw_history, colors["display"]),
    ], colors)


def render_g60_page(canvas: Any, state: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    rect = content_rect(state.window_width, state.window_height)
    top, bottom = split_rows(rect, [0.95, 1.35])
    c1, c2, c3 = split_cols(top, [1.05, 1.0, 1.25])
    draw_card(canvas, c1, "GNSS STATUS", [
        f"status: {state.g60_status}",
        f"antenna: {safe_text(state.g60_antenna_status, precision=None)}",
        f"fix_valid: {state.g60_fix_valid}",
        f"fix_quality: {safe_text(state.g60_fix_quality, precision=None)}",
        f"rmc_status: {safe_text(state.g60_rmc_status, precision=None)}",
    ], colors, status_color(state.g60_status, colors))
    draw_card(canvas, c2, "SATELLITES", [], colors, colors["no_fix"] if not state.g60_fix_valid else colors["ok"])
    x, y, w, h = c2
    draw_big_metric(canvas, (x + 18, y + 50, 95, 75), "Used", state.g60_num_satellites, "", colors, colors["text"], precision=0)
    draw_big_metric(canvas, (x + 135, y + 50, 95, 75), "In View", state.g60_satellites_in_view, "", colors, colors["text"], precision=0)
    draw_quality_bar(canvas, (x + 18, y + 142, w - 36, 22), "HDOP", state.g60_hdop, 4.0, colors)
    draw_quality_bar(canvas, (x + 18, y + 170, w - 36, 22), "PDOP", state.g60_pdop, 6.0, colors)
    draw_card(canvas, c3, "POSITION", [
        f"lat: {_fix_text(state, state.g60_latitude)}",
        f"lon: {_fix_text(state, state.g60_longitude)}",
        f"alt: {_fix_text(state, state.g60_altitude)} m",
        f"speed: {_fix_text(state, state.g60_speed_mps)} m/s",
        f"course: {_fix_text(state, state.g60_course)} DISPLAY ONLY",
    ], colors, colors["ok"] if state.g60_fix_valid else colors["no_fix"])
    map_rect, flags = split_cols(bottom, [1.6, 1.0])
    draw_card(canvas, map_rect, "LOCAL TRAJECTORY", [], colors, colors["no_fix"] if not state.g60_fix_valid else colors["ok"])
    draw_local_track_grid(canvas, inset((map_rect[0], map_rect[1] + 38, map_rect[2], map_rect[3] - 38), 10), state.g60_track, colors, state.g60_fix_valid)
    draw_card(canvas, flags, "GNSS FLAGS", [], colors, colors["info"])
    x, y, w, h = flags
    draw_chip_list(canvas, (x + 16, y + 50, w - 32, 96), ["NO_FIX_NO_RISK", "COURSE_DISPLAY_ONLY", f"G60_FUSION={state.g60_fusion_enabled}", f"G60_ALERT={state.g60_alert_enabled}"], colors)
    draw_card(canvas, (x + 16, y + 155, w - 32, h - 170), "TRACK STATS", [
        f"fix samples: {state.g60_fix_valid_samples}",
        f"distance: {state.g60_distance_m:.1f} m",
        f"max speed: {state.g60_max_speed_mps:.2f} m/s",
        "Waiting for first fix" if not state.g60_fix_valid else "Track active",
    ], colors, colors["border"])


def render_fusion_page(canvas: Any, state: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    rect = content_rect(state.window_width, state.window_height)
    top, bottom = split_rows(rect, [1.2, 0.8])
    nodes = split_cols(top, [1, 1, 1, 1], gap=18)
    draw_flow_node(canvas, nodes[0], "BASE RISK", state.base_risk_status, state.base_risk_score, "LiDAR/YOLO/TTC source", colors, active=True)
    draw_flow_node(canvas, nodes[1], "H30 PITCH/ROLL", state.h30_pose_status, state.h30_pose_score, "Yaw excluded: display only", colors, active=bool(state.h30_fusion_enabled))
    g60_note = "EXCLUDED: NO FIX" if not state.g60_fix_valid else "Speed context only"
    draw_flow_node(canvas, nodes[2], "G60 SPEED", state.g60_context_status, state.g60_context_score, g60_note, colors, active=bool(state.g60_fusion_enabled and state.g60_fix_valid))
    draw_flow_node(canvas, nodes[3], "FINAL RISK", state.final_risk_status, state.final_risk_score, "Max conservative score", colors, active=True)
    for a, b in zip(nodes, nodes[1:]):
        draw_arrow(canvas, (a[0] + a[2] + 4, a[1] + a[3] // 2), (b[0] - 4, b[1] + b[3] // 2), colors)
    src, flags = split_cols(bottom, [1.2, 1.0])
    draw_card(canvas, src, "RISK SOURCE CHIPS", [], colors, status_color(state.final_risk_status, colors))
    draw_chip_list(canvas, (src[0] + 16, src[1] + 52, src[2] - 32, src[3] - 62), state.risk_sources or ["none"], colors)
    draw_card(canvas, flags, "EXCLUSIONS AND FLAGS", [
        "H30 yaw excluded",
        "G60 course excluded",
        "G60 no-fix excluded",
        f"H30_FUSION_ENABLED={state.h30_fusion_enabled}",
        f"G60_FUSION_ENABLED={state.g60_fusion_enabled}",
        "Alerts OFF",
        "No algorithm changes in RC7/RC7.2",
    ], colors, colors["info"])


def render_recording_page(canvas: Any, state: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    rect = content_rect(state.window_width, state.window_height)
    top, bottom = split_rows(rect, [1.0, 1.0])
    rec, replay = split_cols(top, [1.0, 1.0])
    draw_card(canvas, rec, "RECORDER", [], colors, colors["record"] if state.record_enabled else colors["off"])
    x, y, w, h = rec
    draw_status_pill(canvas, x + 18, y + 52, 130, 34, "REC ON" if state.record_enabled else "REC OFF", colors["record"] if state.record_enabled else colors["off"], colors, font_scale=0.54)
    draw_big_metric(canvas, (x + 18, y + 104, 170, 70), "Samples", state.samples_recorded, "", colors, colors["text"], precision=0)
    cv2.putText(canvas, f"elapsed {state.elapsed_s:.1f}s", (x + 220, y + 142), cv2.FONT_HERSHEY_SIMPLEX, 0.52, colors["muted"], 1, cv2.LINE_AA)
    cv2.putText(canvas, f"file {compact_path(state.record_path, 46)}", (x + 18, y + h - 28), cv2.FONT_HERSHEY_SIMPLEX, 0.44, colors["text"], 1, cv2.LINE_AA)
    draw_card(canvas, replay, "REPLAY CONTROL", [
        f"mode: {state.mode.upper()}",
        f"file: {compact_path(state.replay_csv, 48)}",
        f"speed: {state.replay_speed}",
        f"paused: {state.paused}",
        "replay does not open hardware",
    ], colors, colors["replay"] if state.mode == "replay" else colors["info"])
    csvh, marker = split_cols(bottom, [1.0, 1.0])
    draw_card(canvas, csvh, "CSV HEALTH", [
        f"missing_fields: {state.csv_missing_fields}",
        f"empty_values: {state.csv_empty_values}",
        f"latest: {compact_path(state.latest_csv, 52)}",
        "analysis available from RC6.2 tools",
    ], colors)
    draw_card(canvas, marker, "EVENT MARKERS", [
        f"count: {state.event_markers}",
        "marker never triggers risk",
        "marker never triggers alerts",
        "full paths are kept in logs, not UI",
    ], colors, colors["info"])


def render_health_page(canvas: Any, state: Any, colors: dict[str, tuple[int, int, int]]) -> None:
    rect = content_rect(state.window_width, state.window_height)
    top, bottom = split_rows(rect, [0.8, 1.2])
    cells = grid(top, 5, 1, gap=10)
    _health_tile(canvas, cells[0], "Cameras", "OK" if state.cameras_enabled else "OFF", colors)
    _health_tile(canvas, cells[1], "LiDAR", state.lidar_status, colors)
    _health_tile(canvas, cells[2], "H30", state.h30_status, colors)
    _health_tile(canvas, cells[3], "G60", state.g60_status, colors)
    _health_tile(canvas, cells[4], "YOLO", state.yolo_mode.upper(), colors)
    paths, rules = split_cols(bottom, [1.15, 1.0])
    draw_card(canvas, paths, "DEVICE PATHS", [
        f"front: {compact_path(state.front, 44)}",
        f"left:  {compact_path(state.left, 44)}",
        f"right: {compact_path(state.right, 44)}",
        f"LiDAR: {compact_path(state.lidar_port, 48)}",
        f"H30:   {compact_path(state.h30_port, 48)}",
        f"G60:   {compact_path(state.g60_port, 48)}",
    ], colors, colors["border"])
    draw_card(canvas, rules, "INDOOR ENGINEERING RULES", [
        "G60_NO_FIX = INFO/WARN, not FAIL",
        "LiDAR close return = INFO/WARN, not FAIL",
        "H30 valid_rate > 0.95 = OK",
        "No self-mask in RC7",
        "No health check run = INFO",
    ] + (state.health_messages[:4] if state.health_messages else ["No health check run in this session"]), colors, colors["info"])


def _sensor_tile(canvas: Any, rect: tuple[int, int, int, int], icon: str, label: str, status: str, colors: dict[str, tuple[int, int, int]]) -> None:
    accent = status_color(status, colors)
    draw_card(canvas, rect, label.upper(), [], colors, accent)
    x, y, w, h = rect
    cv2.putText(canvas, icon, (x + 16, y + 70), cv2.FONT_HERSHEY_DUPLEX, 0.82, accent, 2, cv2.LINE_AA)
    draw_status_pill(canvas, x + 14, y + h - 42, min(w - 28, 138), 28, str(status), accent, colors)


def _health_tile(canvas: Any, rect: tuple[int, int, int, int], label: str, status: str, colors: dict[str, tuple[int, int, int]]) -> None:
    accent = status_color(status, colors)
    draw_card(canvas, rect, label.upper(), [], colors, accent)
    x, y, w, h = rect
    draw_status_pill(canvas, x + 14, y + 58, min(w - 28, 134), 34, status, accent, colors, font_scale=0.5)


def _short_note(note: Any) -> str:
    text = safe_text(note, default="No active note", precision=None)
    if text == "waiting":
        return "Sensor data initializing"
    return truncate_middle(text, 46)


def _fix_text(state: Any, value: Any) -> str:
    if not state.g60_fix_valid:
        return "n/a"
    return safe_text(value)
