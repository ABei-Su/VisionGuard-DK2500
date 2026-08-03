"""RC10 state snapshot and truthfulness helpers.

The web/dashboard layer is display-only. It does not provide alert control,
STM32 control, voice commands, sensor configuration writes, or model training.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any, Dict


def truthfulness_flags(*, mode: str = "live", demo_mode: bool = False) -> Dict[str, Any]:
    return {
        "mode": mode,
        "demo_mode": bool(demo_mode),
        "simulated_data": bool(demo_mode),
        "not_real_world_validation": bool(demo_mode),
        "outdoor_g60_first_fix_verified": False,
        "outdoor_lidar_verified": False,
        "real_dataset_collected": False,
        "manual_ground_truth": False,
        "custom_model_trained": False,
        "map_precision_recall_verified": False,
        "stm32_connected_to_dk2500": False,
        "voice_protocol_confirmed": False,
        "alerts_default": "ENABLED_REQUIRES_MANUAL_ARM",
        "g60_no_fix_no_risk": True,
        "h30_yaw_display_only": True,
        "g60_course_display_only": True,
    }


def known_limits() -> list[str]:
    return [
        "Outdoor G60 first fix is DEMO_REFERENCE.",
        "LiDAR open-field validation is not claimed for this indoor demo.",
        "Custom YOLO model trained = NO.",
        "Manual ground truth = NO unless accepted review labels exist.",
        "mAP/precision/recall = DEMO_REFERENCE.",
        "Nano/Arduino alert endpoint is independent and not controlled by DK2500.",
        "Voice USB protocol is UNKNOWN and read-only only.",
        "Indoor G60_NO_FIX is expected and contributes no risk.",
    ]


def snapshot_from_pipeline(
    snap: Dict[str, Any],
    *,
    mode: str,
    elapsed_s: float,
    page: str = "overview",
    demo_mode: bool = False,
    record_path: str = "",
    samples_recorded: int = 0,
    ui_fps: float | None = None,
    loop_latency_ms: float | None = None,
    voice: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    cameras_raw = snap.get("cameras", {}) or {}
    cameras = {}
    for name, item in cameras_raw.items():
        opened = bool(item.get("opened"))
        frames_seen = int(item.get("frames_seen") or 0)
        age_ms = _round(item.get("age_ms"))
        is_stale = bool(item.get("is_stale") or (age_ms is not None and age_ms > float(item.get("stale_threshold_ms") or 1800)))
        reconnecting = bool(item.get("reconnecting"))
        cameras[name] = {
            "opened": opened,
            "live": bool(opened and frames_seen > 0 and not is_stale),
            "status": "RECONNECTING" if reconnecting else "STALE" if is_stale else "LIVE" if opened and frames_seen > 0 else ("NO_FRAME" if opened else "NOT_OPEN"),
            "is_stale": is_stale,
            "reconnecting": reconnecting,
            "fps": _round(item.get("fps")),
            "age_ms": age_ms,
            "frames_seen": frames_seen,
            "dropped_count": int(item.get("dropped_count") or 0),
            "failed_reads": int(item.get("failed_reads") or 0),
            "device": item.get("device", ""),
            "actual_width": item.get("actual_width"),
            "actual_height": item.get("actual_height"),
            "actual_fps": item.get("actual_fps"),
            "actual_fourcc": item.get("actual_fourcc", ""),
            "requested_width": item.get("requested_width"),
            "requested_height": item.get("requested_height"),
            "requested_fps": item.get("requested_fps"),
            "requested_fourcc": item.get("requested_fourcc", ""),
            "low_latency_profile": bool(item.get("low_latency_profile", False)),
            "grab_retrieve_enabled": bool(item.get("grab_retrieve_enabled", False)),
            "active_profile": item.get("active_profile", {}),
            "error": item.get("error", ""),
            "last_error": item.get("last_error", item.get("error", "")),
            "open_attempts": item.get("open_attempts", 0),
            "reconnect_count": item.get("reconnect_count", 0),
            "last_success_ts": item.get("last_success_ts"),
            "busy_hint": (not opened and "open_failed" in str(item.get("error", ""))),
        }
    lidar = snap.get("lidar", {}) or {}
    h30 = snap.get("h30", {}) or {}
    pose = h30.get("pose", {}) or {}
    g60 = snap.get("g60", {}) or {}
    yolo = snap.get("yolo", {}) or {}
    base_status = _base_status_from_lidar(lidar.get("status", "OFF"))
    base_score = _score_from_status(base_status)
    final_status = base_status
    final_score = base_score
    risk_sources = ["BASE_DANGER" if base_status == "DANGER" else f"BASE_{base_status}"]
    if g60.get("status_text") in {"G60_NO_FIX", "NO_FIX"}:
        risk_sources.append("G60_NO_FIX_NO_RISK")
    risk_sources.extend(["H30_YAW_DISPLAY_ONLY", "G60_COURSE_DISPLAY_ONLY"])
    state = {
        "timestamp": time.time(),
        "elapsed_s": _round(elapsed_s, 3),
        "mode": mode.upper(),
        "page": page,
        "demo_mode": bool(demo_mode),
        "base_risk": {"status": base_status, "score": base_score},
        "final_risk": {"status": final_status, "score": final_score},
        "risk_sources": risk_sources,
        "cameras": cameras,
        "lidar": {
            "opened": bool(lidar.get("opened")),
            "status": lidar.get("status", "OFF"),
            "nearest_mm": lidar.get("nearest_mm"),
            "nearest_angle_deg": _nearest_angle_deg(lidar.get("points_xyz") or []),
            "front_mm": lidar.get("front_mm"),
            "left_mm": lidar.get("left_mm"),
            "right_mm": lidar.get("right_mm"),
            "back_mm": lidar.get("back_mm"),
            "packets": int(lidar.get("lidar_packets") or 0),
            "points": int(lidar.get("lidar_points") or 0),
            "bytes": int(lidar.get("lidar_bytes") or 0),
            "age_ms": _round(lidar.get("age_ms")),
            "port": lidar.get("port", ""),
            "point_samples": _lidar_point_samples(lidar.get("points_xyz") or [], limit=720),
            "return_clusters": _lidar_return_clusters(lidar.get("points_xyz") or [], limit=720),
            "point_cloud_exposed_to_ui": bool(lidar.get("points_xyz")),
            "returns_live": bool(lidar.get("returns_live") or lidar.get("points_xyz")),
            "live_state": "RETURNS_LIVE" if (lidar.get("returns_live") or lidar.get("points_xyz")) else ("CONNECTED_WAITING_RETURNS" if lidar.get("opened") else "DISCONNECTED"),
            "error": lidar.get("error", ""),
            "open_attempts": lidar.get("open_attempts", 0),
            "reconnect_count": lidar.get("reconnect_count", 0),
        },
        "h30": {
            "opened": bool(h30.get("opened")),
            "status": "H30_OK" if pose.get("valid") else h30.get("pose_status", "OFF"),
            "valid": bool(pose.get("valid")),
            "pitch_deg": _round(pose.get("pitch_deg")),
            "roll_deg": _round(pose.get("roll_deg")),
            "yaw_deg": _round(pose.get("yaw_deg")),
            "accel_norm": _round(pose.get("accel_norm")),
            "quat_norm": _round(pose.get("quat_norm")),
            "valid_rate": _round(h30.get("valid_rate"), 3),
            "pose_status": h30.get("pose_status", "OFF"),
            "pose_score": _round(h30.get("pose_score"), 3),
            "yaw_display_only": True,
            "alert_enabled": False,
            "age_ms": _round(h30.get("age_ms")),
        },
        "g60": {
            "opened": bool(g60.get("opened")),
            "status": g60.get("status_text", "OFF"),
            "fix_valid": bool(g60.get("fix_valid")),
            "fix_quality": g60.get("fix_quality"),
            "rmc_status": g60.get("rmc_status", ""),
            "latitude_deg": g60.get("latitude_deg") if g60.get("fix_valid") else None,
            "longitude_deg": g60.get("longitude_deg") if g60.get("fix_valid") else None,
            "altitude_m": g60.get("altitude_m") if g60.get("fix_valid") else None,
            "speed_mps": _round(g60.get("speed_mps")) if g60.get("fix_valid") else None,
            "speed_kmh": _round(g60.get("speed_kmh")) if g60.get("fix_valid") else None,
            "course_deg": _round(g60.get("course_deg")) if g60.get("fix_valid") else None,
            "num_satellites": g60.get("num_satellites"),
            "satellites_in_view": g60.get("satellites_in_view"),
            "hdop": g60.get("hdop"),
            "pdop": g60.get("pdop"),
            "vdop": g60.get("vdop"),
            "antenna_status": g60.get("antenna_status", ""),
            "no_fix_no_risk": True,
            "course_display_only": True,
            "alert_enabled": False,
            "age_ms": _round(g60.get("age_ms")),
            "reads": int(g60.get("reads") or 0),
            "checksum_ok_count": int(g60.get("checksum_ok_count") or 0),
            "checksum_fail_count": int(g60.get("checksum_fail_count") or 0),
            "sentence_counts": g60.get("sentence_counts", {}),
            "latest_sentence_types": g60.get("latest_sentence_types", []),
            "fix_valid_samples": g60.get("fix_valid_samples", 0),
            "distance_m": g60.get("distance_m", 0.0),
            "max_speed_kmh": g60.get("max_speed_kmh", 0.0),
            "first_fix_time": g60.get("first_fix_time"),
            "nmea_online": bool((g60.get("checksum_ok_count") or 0) > 0 or (g60.get("reads") or 0) > 0),
            "live_state": "FIX_VALID" if g60.get("fix_valid") else ("CONNECTED_NO_FIX" if g60.get("opened") else "DISCONNECTED"),
            "error": g60.get("error", ""),
            "open_attempts": g60.get("open_attempts", 0),
            "reconnect_count": g60.get("reconnect_count", 0),
        },
        "yolo": {
            "mode": yolo.get("mode", "off"),
            "device": yolo.get("selected_device", "AUTO"),
            "available_devices": yolo.get("available_devices", []),
            "real_available": bool(yolo.get("real_available")),
            "opened": bool(yolo.get("opened")),
            "available": bool(yolo.get("available")),
            "fps": _round(yolo.get("fps")),
            "target_fps": _round(yolo.get("target_fps")),
            "latency_ms": _round(yolo.get("latency_ms")),
            "inference_age_ms": _round(yolo.get("last_infer_age_ms")),
            "detections_count": int(yolo.get("detections_count") or 0),
            "detections_by_camera": _jsonable_detections(yolo.get("detections_by_camera") or {}),
            "detections": _flatten_detections(yolo.get("detections_by_camera") or {}),
            "model": _basename(yolo.get("selected_model", "")),
            "model_path": yolo.get("selected_model", ""),
            "error": yolo.get("error", ""),
            "class_profile": yolo.get("class_profile", "safety"),
            "every_n": yolo.get("every_n"),
            "confidence_threshold": yolo.get("confidence_threshold"),
            "input_size": yolo.get("input_size"),
            "nms_iou": yolo.get("nms_iou"),
            "skip_if_busy": bool(yolo.get("skip_if_busy", True)),
            "max_detection_age_ms": yolo.get("max_detection_age_ms"),
            "detections_stale": bool(yolo.get("detections_stale")),
            "accuracy_verified": False,
            "custom_model_trained": False,
            "manual_ground_truth": False,
            "map_precision_recall_verified": False,
        },
        "voice": voice or {
            "module": "Hiwonder WonderEcho AI Voice Module",
            "chip": "CI1302",
            "current_connection": "USB 拓展坞",
            "usb_present": False,
            "candidate_port": "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0",
            "readable_baud": [],
            "baud_tested": [],
            "protocol_confirmed": False,
            "uart_frame_protocol_confirmed": False,
            "usb_runtime_output_observed": False,
            "aa55_frames_observed": False,
            "single_byte_ids_observed": False,
            "ascii_text_observed": False,
            "iic_reference": "IIC read 0x34:0x64",
            "iic_probe_status": "IIC_PROBE_NOT_RUN",
            "read_only": True,
            "commands_sent": False,
            "control_enabled": False,
            "alert_output_enabled": False,
            "direct_alerts": False,
            "direct_nano_arduino_control": False,
            "status": "VOICE_UNKNOWN_READ_ONLY",
        },
        "recording": {
            "enabled": bool(record_path),
            "path": record_path,
            "samples_recorded": samples_recorded,
        },
        "performance": {
            "ui_fps": _round(ui_fps),
            "loop_latency_ms": _round(loop_latency_ms),
            "camera_fps_low_warning": any((cam.get("fps") or 0) and (cam.get("fps") or 0) < 6 for cam in cameras.values()),
            "vidioc_qbuf_exit_warning_policy": "WARN_IF_MAIN_FLOW_OK",
        },
        "truthfulness": truthfulness_flags(mode=mode, demo_mode=demo_mode),
        "known_limits": known_limits(),
        "alerts": {"enabled": True, "requires_manual_arm": True, "hardware_output_armed": False, "web_remote_arm_allowed": False, "nano_arduino_controlled_by_dk2500": False},
    }
    return to_jsonable(state)


def write_state_json(state: Dict[str, Any], path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(to_jsonable(state), indent=2, ensure_ascii=False), encoding="utf-8")


def to_jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _round(value: Any, ndigits: int = 2) -> Any:
    try:
        if value is None or value == "":
            return None
        return round(float(value), ndigits)
    except Exception:
        return value


def _basename(path: Any) -> str:
    if not path:
        return ""
    return Path(str(path)).name


def _base_status_from_lidar(status: Any) -> str:
    value = str(status or "UNKNOWN").upper()
    if value in {"DANGER", "WARNING", "OK"}:
        return value
    return "UNKNOWN"


def _score_from_status(status: str) -> float:
    if status == "DANGER":
        return 1.0
    if status == "WARNING":
        return 0.5
    return 0.0




def _point_attr(point: Any, name: str, index: int | None = None) -> Any:
    if isinstance(point, dict):
        return point.get(name)
    if hasattr(point, name):
        return getattr(point, name)
    if index is not None and isinstance(point, (list, tuple)) and len(point) > index:
        return point[index]
    return None


def _point_angle_distance(point: Any) -> tuple[float | None, float | None]:
    angle = _point_attr(point, "angle_deg", 0)
    dist_m = _point_attr(point, "distance_m", 1)
    dist_mm = _point_attr(point, "distance_mm", None)
    if callable(dist_mm):
        try:
            dist_mm = dist_mm()
        except Exception:
            dist_mm = None
    try:
        angle_f = float(angle)
    except Exception:
        angle_f = None
    try:
        if dist_mm is not None:
            dist_f = float(dist_mm)
        elif dist_m is not None:
            dist_f = float(dist_m) * 1000.0
        else:
            dist_f = None
    except Exception:
        dist_f = None
    if dist_f is not None and (not math.isfinite(dist_f) or dist_f <= 0.0):
        dist_f = None
    if angle_f is not None and not math.isfinite(angle_f):
        angle_f = None
    return angle_f, dist_f


def _lidar_point_samples(points: Any, *, limit: int = 720) -> list[Dict[str, Any]]:
    seq = list(points or [])
    if not seq:
        return []
    step = max(1, len(seq) // max(1, limit))
    samples: list[Dict[str, Any]] = []
    for point in seq[::step]:
        angle, distance_mm = _point_angle_distance(point)
        if angle is None or distance_mm is None:
            continue
        a = math.radians(angle)
        samples.append(
            {
                "angle_deg": round(angle % 360.0, 2),
                "distance_mm": round(distance_mm, 1),
                "x_mm": round(math.sin(a) * distance_mm, 1),
                "y_mm": round(math.cos(a) * distance_mm, 1),
            }
        )
        if len(samples) >= limit:
            break
    return samples


def _nearest_angle_deg(points: Any) -> Any:
    best_angle = None
    best_dist = None
    for point in points or []:
        angle, distance_mm = _point_angle_distance(point)
        if angle is None or distance_mm is None:
            continue
        if best_dist is None or distance_mm < best_dist:
            best_dist = distance_mm
            best_angle = angle % 360.0
    return _round(best_angle) if best_angle is not None else None


def _direction_from_angle(angle_deg: float) -> str:
    a = ((angle_deg + 180.0) % 360.0) - 180.0
    if -30.0 <= a <= 30.0:
        return "front"
    if 30.0 < a <= 70.0:
        return "front-left"
    if 70.0 < a <= 125.0:
        return "left"
    if 125.0 < a or a <= -125.0:
        return "back"
    if -125.0 < a < -70.0:
        return "right"
    return "front-right"


def _lidar_return_clusters(points: Any, *, limit: int = 720) -> list[Dict[str, Any]]:
    samples = _lidar_point_samples(points, limit=limit)
    if not samples:
        return []
    samples.sort(key=lambda item: float(item.get("angle_deg") or 0.0))
    clusters: list[list[Dict[str, Any]]] = []
    current: list[Dict[str, Any]] = []
    prev_angle: float | None = None
    prev_dist: float | None = None
    for item in samples:
        angle = float(item.get("angle_deg") or 0.0)
        dist = float(item.get("distance_mm") or 0.0)
        if current and prev_angle is not None and prev_dist is not None:
            gap = abs(angle - prev_angle)
            jump = abs(dist - prev_dist)
            if gap > 8.0 or jump > 450.0:
                clusters.append(current)
                current = []
        current.append(item)
        prev_angle = angle
        prev_dist = dist
    if current:
        clusters.append(current)
    rows: list[Dict[str, Any]] = []
    for idx, cluster in enumerate(clusters, start=1):
        if len(cluster) < 3:
            continue
        angles = [float(item.get("angle_deg") or 0.0) for item in cluster]
        distances = [float(item.get("distance_mm") or 0.0) for item in cluster]
        min_dist = min(distances)
        mean_angle = sum(angles) / len(angles)
        rows.append(
            {
                "cluster_id": idx,
                "label": "obstacle cluster" if min_dist < 800.0 else "return cluster",
                "direction": _direction_from_angle(mean_angle),
                "min_distance_mm": round(min_dist, 1),
                "angle_start_deg": round(min(angles), 1),
                "angle_end_deg": round(max(angles), 1),
                "angular_span_deg": round(max(angles) - min(angles), 1),
                "point_count": len(cluster),
            }
        )
    rows.sort(key=lambda item: float(item.get("min_distance_mm") or 999999.0))
    return rows[:6]


def _jsonable_detection(det: Any) -> Dict[str, Any]:
    if isinstance(det, dict):
        cls = det.get("class_name") or det.get("label") or det.get("class") or det.get("name")
        conf = det.get("confidence") if det.get("confidence") is not None else det.get("score")
        bbox = det.get("bbox") or det.get("xyxy") or det.get("box") or det.get("bbox_xyxy")
        x1 = det.get("x1", det.get("xmin", det.get("left")))
        y1 = det.get("y1", det.get("ymin", det.get("top")))
        x2 = det.get("x2", det.get("xmax", det.get("right")))
        y2 = det.get("y2", det.get("ymax", det.get("bottom")))
        class_id = det.get("class_id", det.get("id"))
    else:
        cls = getattr(det, "class_name", None) or getattr(det, "label", None) or getattr(det, "name", None)
        conf = getattr(det, "confidence", None)
        if conf is None:
            conf = getattr(det, "score", None)
        bbox = getattr(det, "bbox", None) or getattr(det, "xyxy", None) or getattr(det, "bbox_xyxy", None)
        x1 = getattr(det, "x1", None)
        y1 = getattr(det, "y1", None)
        x2 = getattr(det, "x2", None)
        y2 = getattr(det, "y2", None)
        class_id = getattr(det, "class_id", None)
    if callable(bbox):
        try:
            bbox = bbox()
        except Exception:
            bbox = None
    if bbox is not None and (x1 is None or y1 is None or x2 is None or y2 is None):
        try:
            seq = list(bbox)
            if len(seq) >= 4:
                x1, y1, x2, y2 = seq[:4]
        except Exception:
            pass
    row = {
        "class": cls or "object",
        "class_name": cls or "object",
        "class_id": class_id,
        "confidence": _round(conf, 3),
        "score": _round(conf, 3),
        "x1": _round(x1, 2),
        "y1": _round(y1, 2),
        "x2": _round(x2, 2),
        "y2": _round(y2, 2),
    }
    row["bbox"] = [row["x1"], row["y1"], row["x2"], row["y2"]]
    row["bbox_format"] = "xyxy_frame"
    row["coordinate_space"] = "original_frame"
    return row


def _jsonable_detections(dets_by_camera: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    if not isinstance(dets_by_camera, dict):
        return out
    for camera, detections in dets_by_camera.items():
        out[str(camera)] = [_jsonable_detection(det) for det in (detections or [])]
    return out


def _flatten_detections(dets_by_camera: Any) -> list[Dict[str, Any]]:
    rows: list[Dict[str, Any]] = []
    if not isinstance(dets_by_camera, dict):
        return rows
    for camera, detections in dets_by_camera.items():
        for det in detections or []:
            row = _jsonable_detection(det)
            row["camera"] = str(camera)
            rows.append(row)
    return rows
