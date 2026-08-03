#!/usr/bin/env python3
"""Capture helmet-mounted camera screenshots for human orientation review."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any

from helmet_mount_common import (
    CAMERA_DIR,
    CAMERA_MAP,
    CONFIG_PATH,
    load_config,
    save_config,
    iso_now,
    ts,
    write_json,
    write_md,
)

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore
    np = None  # type: ignore


ROLE_FILE = {
    "front_main": "front_main_video0",
    "rear_left": "rear_left_video2",
    "rear_right": "rear_right_video4",
}


def main() -> int:
    args = parse_args()
    stamp = ts()
    CAMERA_DIR.mkdir(parents=True, exist_ok=True)
    results: dict[str, Any] = {}
    image_paths: dict[str, str] = {}
    for role, device in CAMERA_MAP.items():
        transform = transform_for(role, args)
        frame, stats = capture_camera(role, device, args.seconds, transform)
        path = CAMERA_DIR / f"{ROLE_FILE[role]}_{stamp}.png"
        save_image(path, frame)
        image_paths[role] = str(path)
        results[role] = {
            "role": role,
            "device": device,
            "frame_ok": bool(stats["frame_ok"]),
            "frames_read": stats["frames_read"],
            "failed_reads": stats["failed_reads"],
            "width": stats["width"],
            "height": stats["height"],
            "transform": transform,
            "verified_by_human": mark_ok_for(role, args),
            "image_path": str(path),
            "status": "PASS" if stats["frame_ok"] else "FAIL",
            "note": "Human must confirm physical direction; USB order is not trusted.",
        }
    contact_path = CAMERA_DIR / f"camera_contact_sheet_{stamp}.png"
    save_contact_sheet(contact_path, results, image_paths)
    status = "FAIL" if any(item["status"] == "FAIL" for item in results.values()) else "PASS"
    config_backup = None
    if args.write_config:
        config_backup = update_config(results)
    data = {
        "generated_by": "visionguard_helmet_camera_orientation_check.py",
        "timestamp": iso_now(),
        "status": status,
        "seconds": args.seconds,
        "config_path": str(CONFIG_PATH),
        "config_written": bool(args.write_config),
        "config_backup": str(config_backup) if config_backup else None,
        "camera_mapping_changed": False,
        "requires_human_confirmation": True,
        "results": results,
        "contact_sheet": str(contact_path),
    }
    json_path = CAMERA_DIR / f"camera_orientation_check_{stamp}.json"
    md_path = CAMERA_DIR / f"camera_orientation_check_{stamp}.md"
    write_json(json_path, data)
    write_md(
        md_path,
        "VisionGuard Helmet Camera Orientation Check",
        data,
        [
            "",
            "## Manual Checklist",
            "",
            "- Confirm `front_main` is really looking forward.",
            "- Confirm `rear_left` is really the left-rear view.",
            "- Confirm `rear_right` is really the right-rear view.",
            "- If a view is rotated or mirrored, rerun with the display transform flags and `--write-config`.",
            "- This script never changes `/dev/video0`, `/dev/video2`, or `/dev/video4` mapping.",
            f"- Contact sheet: `{contact_path}`",
        ],
    )
    print(f"HELMET_CAMERA_ORIENTATION_{status}")
    print(f"contact_sheet={contact_path}")
    print(f"json={json_path}")
    print(f"md={md_path}")
    return 0 if status == "PASS" else 2


def capture_camera(role: str, device: str, seconds: float, transform: dict[str, Any]) -> tuple[Any, dict[str, Any]]:
    if cv2 is None or np is None:
        return placeholder(role, device, "cv2 not available"), {"frame_ok": False, "frames_read": 0, "failed_reads": 0, "width": 0, "height": 0}
    cap = cv2.VideoCapture(device)
    if cap is None or not cap.isOpened():
        return placeholder(role, device, "camera open failed"), {"frame_ok": False, "frames_read": 0, "failed_reads": 0, "width": 0, "height": 0}
    start = time.monotonic()
    frames_read = 0
    failed_reads = 0
    last = None
    deadline = start + max(0.5, seconds)
    try:
        while time.monotonic() < deadline and frames_read < 10:
            ok, frame = cap.read()
            if ok and frame is not None:
                frames_read += 1
                last = apply_transform(frame, transform)
            else:
                failed_reads += 1
                time.sleep(0.03)
            if frames_read >= 10 and time.monotonic() - start >= seconds:
                break
    finally:
        try:
            cap.release()
        except Exception:
            pass
    if last is None:
        return placeholder(role, device, "no live frame"), {"frame_ok": False, "frames_read": frames_read, "failed_reads": failed_reads, "width": 0, "height": 0}
    annotated = annotate(last, role, device, True)
    return annotated, {
        "frame_ok": True,
        "frames_read": frames_read,
        "failed_reads": failed_reads,
        "width": int(last.shape[1]),
        "height": int(last.shape[0]),
    }


def apply_transform(frame: Any, transform: dict[str, Any]) -> Any:
    out = frame
    rotate = int(transform.get("rotate_deg") or 0)
    if cv2 is not None:
        if rotate == 90:
            out = cv2.rotate(out, cv2.ROTATE_90_CLOCKWISE)
        elif rotate == 180:
            out = cv2.rotate(out, cv2.ROTATE_180)
        elif rotate == 270:
            out = cv2.rotate(out, cv2.ROTATE_90_COUNTERCLOCKWISE)
        if transform.get("flip_horizontal"):
            out = cv2.flip(out, 1)
        if transform.get("flip_vertical"):
            out = cv2.flip(out, 0)
    return out


def annotate(frame: Any, role: str, device: str, ok: bool) -> Any:
    if cv2 is None:
        return frame
    out = frame.copy()
    h, w = out.shape[:2]
    bar_h = max(72, h // 12)
    cv2.rectangle(out, (0, 0), (w, bar_h), (5, 11, 20), -1)
    color = (34, 197, 94) if ok else (239, 68, 68)
    cv2.putText(out, f"{role}  {device}", (24, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (229, 242, 255), 2, cv2.LINE_AA)
    cv2.putText(out, f"{'FRAME OK' if ok else 'FRAME FAIL'}  {iso_now()}", (24, 64), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)
    return out


def placeholder(role: str, device: str, reason: str) -> Any:
    if np is None or cv2 is None:
        return None
    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    img[:] = (20, 11, 5)
    for x in range(0, 1280, 80):
        cv2.line(img, (x, 0), (x, 720), (40, 63, 95), 1)
    for y in range(0, 720, 80):
        cv2.line(img, (0, y), (1280, y), (40, 63, 95), 1)
    cv2.putText(img, role, (54, 90), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (229, 242, 255), 3, cv2.LINE_AA)
    cv2.putText(img, device, (54, 136), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (148, 163, 184), 2, cv2.LINE_AA)
    cv2.putText(img, "NO LIVE FRAME", (54, 360), cv2.FONT_HERSHEY_SIMPLEX, 1.8, (56, 189, 248), 4, cv2.LINE_AA)
    cv2.putText(img, reason, (54, 414), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (245, 158, 11), 2, cv2.LINE_AA)
    return annotate(img, role, device, False)


def save_image(path: Path, image: Any) -> None:
    if cv2 is None or image is None:
        path.write_bytes(b"")
        return
    cv2.imwrite(str(path), image)


def save_contact_sheet(path: Path, results: dict[str, Any], image_paths: dict[str, str]) -> None:
    if cv2 is None or np is None:
        path.write_bytes(b"")
        return
    tiles = []
    for role in ("front_main", "rear_left", "rear_right"):
        image = cv2.imread(image_paths[role])
        if image is None:
            image = placeholder(role, CAMERA_MAP[role], "image load failed")
        image = cv2.resize(image, (640, 360), interpolation=cv2.INTER_AREA)
        cv2.rectangle(image, (0, 318), (640, 360), (15, 23, 42), -1)
        cv2.putText(image, f"{role}  human_confirm={results[role]['verified_by_human']}", (18, 346), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (229, 242, 255), 1, cv2.LINE_AA)
        tiles.append(image)
    sheet = np.zeros((420, 2010, 3), dtype=np.uint8)
    sheet[:] = (5, 11, 20)
    x = 30
    for tile in tiles:
        sheet[30:390, x : x + 640] = tile
        x += 660
    cv2.imwrite(str(path), sheet)


def transform_for(role: str, args: argparse.Namespace) -> dict[str, Any]:
    return {
        "rotate_deg": {
            "front_main": args.rotate_front,
            "rear_left": args.rotate_rear_left,
            "rear_right": args.rotate_rear_right,
        }[role],
        "flip_horizontal": {
            "front_main": args.flip_front_h,
            "rear_left": args.flip_rear_left_h,
            "rear_right": args.flip_rear_right_h,
        }[role],
        "flip_vertical": False,
    }


def mark_ok_for(role: str, args: argparse.Namespace) -> bool:
    return bool(
        {
            "front_main": args.mark_front_ok,
            "rear_left": args.mark_rear_left_ok,
            "rear_right": args.mark_rear_right_ok,
        }[role]
    )


def update_config(results: dict[str, Any]) -> Path | None:
    config = load_config()
    camera = config.setdefault("camera", {})
    for role, result in results.items():
        item = camera.setdefault(role, {})
        item["device"] = result["device"]
        item["role"] = role
        item["rotate_deg"] = result["transform"]["rotate_deg"]
        item["flip_horizontal"] = result["transform"]["flip_horizontal"]
        item["flip_vertical"] = result["transform"]["flip_vertical"]
        item["verified_by_human"] = bool(result["verified_by_human"])
    return save_config(config)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Helmet camera orientation check")
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--mark-front-ok", action="store_true")
    parser.add_argument("--mark-rear-left-ok", action="store_true")
    parser.add_argument("--mark-rear-right-ok", action="store_true")
    parser.add_argument("--rotate-front", type=int, choices=(0, 90, 180, 270), default=0)
    parser.add_argument("--rotate-rear-left", type=int, choices=(0, 90, 180, 270), default=0)
    parser.add_argument("--rotate-rear-right", type=int, choices=(0, 90, 180, 270), default=0)
    parser.add_argument("--flip-front-h", action="store_true")
    parser.add_argument("--flip-rear-left-h", action="store_true")
    parser.add_argument("--flip-rear-right-h", action="store_true")
    parser.add_argument("--write-config", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(main())
