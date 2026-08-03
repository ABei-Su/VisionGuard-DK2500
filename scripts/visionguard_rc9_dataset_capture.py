#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore
    np = None  # type: ignore

from visionguard.dataset.rc9_dataset_schema import DETECTION_FIELDS, FRAME_FIELDS, SENSOR_FIELDS, session_json_template
from visionguard.runtime.rc8_async_pipeline import RC8Pipeline

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
DEFAULT_H30_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"
DEFAULT_G60_PORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"


def main() -> int:
    args = parse_args()
    if cv2 is None:
        print("RC9_DATASET_CAPTURE_FAIL reason=cv2_unavailable")
        return 1
    session_id = args.session_name or time.strftime("rc9_%Y%m%d_%H%M%S")
    session = ROOT / "datasets" / "visionguard" / "sessions" / session_id
    _make_session_dirs(session)
    frames_file = (session / "metadata" / "frames.csv").open("w", newline="", encoding="utf-8")
    sensors_file = (session / "metadata" / "sensors.csv").open("w", newline="", encoding="utf-8")
    det_file = (session / "metadata" / "detections.csv").open("w", newline="", encoding="utf-8")
    frame_writer = csv.DictWriter(frames_file, fieldnames=FRAME_FIELDS)
    sensor_writer = csv.DictWriter(sensors_file, fieldnames=SENSOR_FIELDS)
    det_writer = csv.DictWriter(det_file, fieldnames=DETECTION_FIELDS)
    frame_writer.writeheader(); sensor_writer.writeheader(); det_writer.writeheader()
    pipe_args = _pipeline_args(args)
    pipeline = RC8Pipeline(pipe_args)
    counts = {"front": 0, "rear_left": 0, "rear_right": 0}
    detections_count = 0
    frame_id = 0
    preview_images = []
    start = time.time()
    next_sample = start
    pipeline.start()
    try:
        while time.time() - start < args.seconds:
            now = time.time()
            if now < next_sample:
                time.sleep(min(0.02, next_sample - now))
                continue
            next_sample += 1.0 / max(0.1, args.fps)
            frame_id += 1
            snap = pipeline.snapshot()
            sensors = _sensor_row(now, snap)
            sensor_writer.writerow(sensors)
            if frame_id % max(1, args.save_every_n) != 0:
                continue
            yolo = snap.get("yolo", {})
            dets_by_cam = yolo.get("detections_by_camera", {}) or {}
            for internal, folder in (("front_main", "front"), ("rear_left", "rear_left"), ("rear_right", "rear_right")):
                cam = snap.get("cameras", {}).get(internal, {})
                frame = cam.get("frame")
                if frame is None:
                    continue
                h, w = frame.shape[:2]
                rel = Path("images") / folder / f"{frame_id:06d}.jpg"
                out = session / rel
                cv2.imwrite(str(out), frame)
                counts[folder] += 1
                frame_writer.writerow(
                    {
                        "timestamp": f"{now:.6f}",
                        "frame_id": frame_id,
                        "camera": folder,
                        "image_path": str(rel),
                        "width": w,
                        "height": h,
                        "saved": True,
                        "camera_age_ms": _fmt(cam.get("age_ms")),
                    }
                )
                dets = dets_by_cam.get(internal, []) if args.enable_yolo else []
                if dets:
                    preview = frame.copy()
                    for det in dets:
                        detections_count += 1
                        row = _det_row(now, frame_id, folder, str(rel), det, yolo)
                        det_writer.writerow(row)
                        _draw_det(preview, det)
                    if folder == "front":
                        prev_rel = Path("preview") / "front_boxes" / f"{frame_id:06d}.jpg"
                        cv2.imwrite(str(session / prev_rel), preview)
                        preview_images.append(preview)
                elif folder == "front" and len(preview_images) < 12:
                    preview_images.append(frame.copy())
        frames_file.close(); sensors_file.close(); det_file.close()
    finally:
        pipeline.stop()
        for f in (frames_file, sensors_file, det_file):
            try:
                f.close()
            except Exception:
                pass
    _write_contact_sheet(session, preview_images)
    session_data = session_json_template(session_id, args.note)
    session_data.update(
        {
            "seconds": args.seconds,
            "fps": args.fps,
            "save_every_n": args.save_every_n,
            "frames_per_camera": counts,
            "detections_count": detections_count,
            "labels_are_pseudo": bool(args.enable_yolo and detections_count > 0),
            "manual_ground_truth": False,
            "yolo_mode": args.yolo_mode if args.enable_yolo else "off",
            "yolo_real_available": bool(_last_yolo(snap).get("real_available")) if "snap" in locals() else False,
            "yolo_device": _last_yolo(snap).get("selected_device") if "snap" in locals() else "OFF",
        }
    )
    (session / "metadata" / "session.json").write_text(json.dumps(session_data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (session / "README.md").write_text(
        "# VisionGuard RC9 Dataset Session\n\nThis session contains captured images and sensor metadata. YOLO detections, if present, are pseudo labels, not manual ground truth.\n",
        encoding="utf-8",
    )
    lidar = snap.get("lidar", {}) if "snap" in locals() else {}
    h30 = snap.get("h30", {}) if "snap" in locals() else {}
    g60 = snap.get("g60", {}) if "snap" in locals() else {}
    yolo = snap.get("yolo", {}) if "snap" in locals() else {}
    print(
        "RC9_DATASET_CAPTURE_PASS "
        f"session_path={session} frames_front={counts['front']} frames_rear_left={counts['rear_left']} "
        f"frames_rear_right={counts['rear_right']} lidar_packets={lidar.get('lidar_packets', 0)} "
        f"lidar_points={lidar.get('lidar_points', 0)} h30_valid_rate={_fmt(h30.get('valid_rate'))} "
        f"g60_status={g60.get('status_text', 'OFF')} YOLO_REAL_AVAILABLE={bool(yolo.get('real_available'))} "
        f"yolo_device={yolo.get('selected_device', 'OFF')} detections_count={detections_count} "
        f"labels_are_pseudo={bool(args.enable_yolo and detections_count > 0)} manual_ground_truth=False"
    )
    return 0


def _pipeline_args(args: argparse.Namespace) -> SimpleNamespace:
    return SimpleNamespace(
        enable_cameras=args.enable_cameras,
        front=args.front,
        left=args.left,
        right=args.right,
        enable_lidar=args.enable_lidar,
        lidar_port=args.lidar_port,
        lidar_baud=args.lidar_baud,
        enable_h30_ui=args.enable_h30_ui,
        enable_h30_record=False,
        enable_h30_shadow_risk=False,
        enable_h30_fusion=False,
        h30_port=args.h30_port,
        h30_baud=args.h30_baud,
        h30_warn_deg=25.0,
        h30_danger_deg=45.0,
        h30_debounce_seconds=0.5,
        enable_g60_ui=args.enable_g60_ui,
        enable_g60_record=False,
        enable_g60_shadow_context=False,
        enable_g60_fusion=False,
        g60_port=args.g60_port,
        g60_baud=args.g60_baud,
        g60_stale_seconds=3.0,
        g60_min_satellites=4,
        g60_max_hdop=4.0,
        yolo_mode=args.yolo_mode if args.enable_yolo else "off",
        yolo_device=args.yolo_device,
        prefer_int8=args.prefer_int8,
        yolo_model="",
        yolo_cameras="front",
        yolo_every_n=1,
        yolo_target_fps=args.fps,
        class_profile="safety",
        det_thres=0.25,
    )


def _make_session_dirs(session: Path) -> None:
    for sub in ("images/front", "images/rear_left", "images/rear_right", "preview/front_boxes", "metadata", "preview"):
        (session / sub).mkdir(parents=True, exist_ok=True)


def _sensor_row(ts: float, snap: dict) -> dict:
    lidar = snap.get("lidar", {})
    h30 = snap.get("h30", {})
    pose = h30.get("pose", {}) or {}
    g60 = snap.get("g60", {})
    return {
        "timestamp": f"{ts:.6f}",
        "lidar_nearest_mm": lidar.get("nearest_mm"),
        "lidar_front_mm": lidar.get("front_mm"),
        "lidar_left_mm": lidar.get("left_mm"),
        "lidar_right_mm": lidar.get("right_mm"),
        "lidar_back_mm": lidar.get("back_mm"),
        "h30_valid": pose.get("valid"),
        "h30_pitch_deg": pose.get("pitch_deg"),
        "h30_roll_deg": pose.get("roll_deg"),
        "h30_yaw_deg": pose.get("yaw_deg"),
        "g60_status": g60.get("status_text"),
        "g60_fix_valid": g60.get("fix_valid"),
        "g60_satellites": g60.get("num_satellites"),
        "g60_antenna_status": g60.get("antenna_status"),
        "base_risk": lidar.get("status"),
        "final_risk": lidar.get("status"),
        "risk_sources": f"BASE_{lidar.get('status', 'UNKNOWN')}",
    }


def _det_row(ts: float, frame_id: int, camera: str, image_path: str, det: object, yolo: dict) -> dict:
    return {
        "timestamp": f"{ts:.6f}",
        "frame_id": frame_id,
        "camera": camera,
        "image_path": image_path,
        "class_id": getattr(det, "class_id", ""),
        "class_name": getattr(det, "class_name", ""),
        "confidence": getattr(det, "confidence", ""),
        "x1": getattr(det, "x1", ""),
        "y1": getattr(det, "y1", ""),
        "x2": getattr(det, "x2", ""),
        "y2": getattr(det, "y2", ""),
        "pseudo_label_source": "COCO_BASELINE_TEACHER_OPENVINO",
        "yolo_device": yolo.get("selected_device", ""),
        "yolo_latency_ms": yolo.get("latency_ms", ""),
    }


def _draw_det(img: object, det: object) -> None:
    try:
        x1, y1, x2, y2 = [int(getattr(det, k)) for k in ("x1", "y1", "x2", "y2")]
        label = f"{getattr(det, 'class_name', 'obj')} {float(getattr(det, 'confidence', 0.0)):.2f}"
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 220, 120), 2)
        cv2.putText(img, label, (x1, max(20, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 220, 120), 2)
    except Exception:
        pass


def _write_contact_sheet(session: Path, imgs: list) -> None:
    if cv2 is None or np is None or not imgs:
        return
    thumbs = [cv2.resize(img, (320, 180)) for img in imgs[:12]]
    while len(thumbs) % 4:
        thumbs.append(np.zeros((180, 320, 3), dtype=np.uint8))
    sheet = np.vstack([np.hstack(thumbs[i : i + 4]) for i in range(0, len(thumbs), 4)])
    cv2.imwrite(str(session / "preview" / "contact_sheet.png"), sheet)


def _last_yolo(snap: dict) -> dict:
    return snap.get("yolo", {}) if snap else {}


def _fmt(value: object) -> str:
    try:
        if value is None:
            return "n/a"
        return f"{float(value):.3f}"
    except Exception:
        return str(value)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="RC9 dataset capture tool")
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--fps", type=float, default=5.0)
    parser.add_argument("--save-every-n", type=int, default=2)
    parser.add_argument("--enable-cameras", action="store_true")
    parser.add_argument("--enable-lidar", action="store_true")
    parser.add_argument("--enable-h30-ui", action="store_true")
    parser.add_argument("--enable-g60-ui", action="store_true")
    parser.add_argument("--enable-yolo", action="store_true")
    parser.add_argument("--yolo-mode", choices=("off", "real", "mock"), default="off")
    parser.add_argument("--yolo-device", choices=("AUTO", "NPU", "CPU"), default="AUTO")
    parser.add_argument("--prefer-int8", action="store_true")
    parser.add_argument("--session-name", default="")
    parser.add_argument("--note", default="")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default=DEFAULT_LIDAR_PORT)
    parser.add_argument("--lidar-baud", type=int, default=230400)
    parser.add_argument("--h30-port", default=DEFAULT_H30_PORT)
    parser.add_argument("--h30-baud", type=int, default=460800)
    parser.add_argument("--g60-port", default=DEFAULT_G60_PORT)
    parser.add_argument("--g60-baud", type=int, default=9600)
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
