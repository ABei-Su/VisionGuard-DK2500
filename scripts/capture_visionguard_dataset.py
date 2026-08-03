#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
import logging
import sys
import time
from collections import deque
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cv2
import numpy as np

from visionguard.fusion.lidar_sector_filter import LidarSectorFilter, LidarSectorFilterConfig
from visionguard.lidar.tmini_plus import TMiniPlusLidar
from visionguard.lidar.types import LidarPoint

LOGGER = logging.getLogger("capture_visionguard_dataset")
FOURCC = "MJPG"


def main() -> int:
    base = _load_base_console()
    parser = _build_parser()
    args = parser.parse_args()
    base._setup_logging()

    session = args.session_name or time.strftime("session_%Y%m%d_%H%M%S")
    out_dir = ROOT / "dataset" / "raw" / session
    front_dir = out_dir / "front"
    left_dir = out_dir / "left"
    right_dir = out_dir / "right"
    lidar_dir = out_dir / "lidar"
    for directory in (front_dir, left_dir, right_dir, lidar_dir):
        directory.mkdir(parents=True, exist_ok=True)

    cameras = {
        "front": base.CameraRuntime("front", "FRONT_MAIN", args.front),
        "left": base.CameraRuntime("left", "REAR_LEFT", args.left),
        "right": base.CameraRuntime("right", "REAR_RIGHT", args.right),
    }
    lidar_runtime = base.LidarRuntime(
        lidar=TMiniPlusLidar(
            port=args.lidar_port,
            baud=args.lidar_baud,
            mode="real",
            timeout=0.02,
            scenario="clear_room",
            angle_offset_deg=args.angle_offset_deg,
            max_distance_m=12.0,
            smoothing_alpha=None,
            history_size=1,
        )
    )
    lidar_filter = LidarSectorFilter(LidarSectorFilterConfig(min_distance_mm=args.min_distance_mm))
    point_history: deque[tuple[float, LidarPoint]] = deque(maxlen=20000)
    writer = _open_video(out_dir / "preview.mp4", args.width, args.height) if args.record_video else None

    metadata = {
        "timestamp": time.time(),
        "session_name": session,
        "scene": args.scene,
        "device_mapping": {
            "front_main": args.front,
            "rear_left": args.left,
            "rear_right": args.right,
            "lidar": args.lidar_port,
        },
        "camera": {"fourcc": FOURCC, "width": args.width, "height": args.height, "fps": args.fps},
        "lidar": {"port": args.lidar_port, "baud": args.lidar_baud, "min_distance_mm": args.min_distance_mm},
        "yolo_model": "models/yolov8n_openvino_model/yolov8n.xml" if args.with_yolo_preview else None,
        "purpose": "raw VisionGuard dataset capture for later CVAT/Label Studio annotation",
    }
    (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    LOGGER.info("Dataset capture start: session=%s scene=%s output=%s", session, args.scene, out_dir)

    start_s = time.monotonic()
    last_save_s = 0.0
    saved = 0
    try:
        now_s = time.monotonic()
        for cam in cameras.values():
            base._try_open_camera(cam, args.width, args.height, args.fps, now_s)
        base._try_open_lidar(lidar_runtime, now_s)
        while True:
            now_s = time.monotonic()
            elapsed = now_s - start_s
            if args.seconds > 0 and elapsed >= args.seconds:
                break
            for cam in cameras.values():
                base._read_camera(cam, args.width, args.height, args.fps, now_s)
            base._read_lidar(lidar_runtime, point_history, args.min_distance_mm, now_s)
            _prune_points(point_history, now_s)
            summary = base._summarize_points(lidar_runtime.lidar, point_history, args.angle_offset_deg)
            lidar_state = lidar_filter.update(summary, [point for _, point in point_history])

            if now_s - last_save_s >= 1.0 / max(0.1, args.fps_save):
                saved += 1
                stem = f"{saved:06d}"
                for key, directory in (("front", front_dir), ("left", left_dir), ("right", right_dir)):
                    frame = cameras[key].last_frame
                    if frame is not None:
                        cv2.imwrite(str(directory / f"{stem}.jpg"), frame)
                (lidar_dir / f"{stem}.json").write_text(
                    json.dumps(_lidar_payload(lidar_state, lidar_runtime), indent=2),
                    encoding="utf-8",
                )
                if writer is not None and cameras["front"].last_frame is not None:
                    writer.write(cameras["front"].last_frame)
                last_save_s = now_s
            if args.headless and int(elapsed) != int(max(0.0, elapsed - 0.03)):
                pass
    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    finally:
        for cam in cameras.values():
            base._release_camera(cam)
        try:
            lidar_runtime.lidar.close()
        except Exception:
            pass
        if writer is not None:
            writer.release()

    LOGGER.info("Dataset capture stopped: session=%s saved_frames=%d output=%s lidar_packets=%d lidar_points=%d", session, saved, out_dir, lidar_runtime.lidar.packets_received, lidar_runtime.lidar.points_received)
    print(f"SESSION_DIR={out_dir}")
    print(f"SAVED_FRAMES={saved}")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Capture three-camera frames and LiDAR summaries for a VisionGuard raw dataset session.")
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default="/dev/ttyUSB0")
    parser.add_argument("--lidar-baud", type=int, default=230400)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--fps-save", type=float, default=2.0)
    parser.add_argument("--session-name", default="")
    parser.add_argument("--scene", default="indoor_lab", choices=("indoor_lab", "daylight", "night", "backlight", "road_static", "road_dynamic"))
    parser.add_argument("--record-video", action="store_true")
    parser.add_argument("--with-yolo-preview", action="store_true")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--min-distance-mm", type=float, default=250.0)
    parser.add_argument("--angle-offset-deg", type=float, default=0.0)
    return parser


def _load_base_console() -> Any:
    path = ROOT / "scripts" / "visionguard_operator_console.py"
    spec = importlib.util.spec_from_file_location("visionguard_operator_console_base_capture", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _prune_points(history: deque[tuple[float, LidarPoint]], now_s: float) -> None:
    while history and now_s - history[0][0] > 0.65:
        history.popleft()


def _lidar_payload(lidar_state: Any, lidar_runtime: Any) -> dict[str, Any]:
    return {
        "timestamp": time.time(),
        "nearest_mm": lidar_state.nearest_mm,
        "front_mm": lidar_state.front_mm,
        "left_mm": lidar_state.left_mm,
        "right_mm": lidar_state.right_mm,
        "back_mm": lidar_state.back_mm,
        "active_sector": lidar_state.active_sector,
        "sector_distance_mm": lidar_state.sector_distance_mm,
        "packets": lidar_runtime.lidar.packets_received,
        "points": lidar_runtime.lidar.points_received,
    }


def _open_video(path: Path, width: int, height: int) -> cv2.VideoWriter | None:
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 20.0, (width, height))
    return writer if writer.isOpened() else None


if __name__ == "__main__":
    raise SystemExit(main())

