#!/usr/bin/env python3
"""Helmet-mounted camera node scanner and display binding wizard.

This tool is display/config-layer only. It does not modify camera adapters,
LiDAR/H30/G60 parsers, RC12 runtime internals, Nano/Arduino, alerts, models, or
training artifacts.
"""

from __future__ import annotations

import argparse
import glob
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore
    np = None  # type: ignore

from helmet_mount_common import (  # noqa: E402
    CONFIG_PATH,
    ensure_dirs,
    iso_now,
    load_config,
    save_config,
    ts,
    write_json,
    write_md,
)

OUT_DIR = ROOT / "reports" / "helmet_mount" / "camera_rebind"
ROLES = ("front_main", "rear_left", "rear_right")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VisionGuard helmet camera rebind wizard")
    p.add_argument("--seconds", type=float, default=5.0, help="scan grace period; reads are bounded per node")
    p.add_argument("--front", default="", help="human-selected front_main device, e.g. /dev/video4")
    p.add_argument("--rear-left", default="", help="human-selected rear_left device")
    p.add_argument("--rear-right", default="", help="human-selected rear_right device")
    p.add_argument("--flip-front-h", action="store_true")
    p.add_argument("--flip-rear-left-h", action="store_true")
    p.add_argument("--flip-rear-right-h", action="store_true")
    p.add_argument("--flip-front-v", action="store_true")
    p.add_argument("--flip-rear-left-v", action="store_true")
    p.add_argument("--flip-rear-right-v", action="store_true")
    p.add_argument("--rotate-front", type=int, choices=(0, 90, 180, 270), default=0)
    p.add_argument("--rotate-rear-left", type=int, choices=(0, 90, 180, 270), default=0)
    p.add_argument("--rotate-rear-right", type=int, choices=(0, 90, 180, 270), default=0)
    p.add_argument("--swap-left-right", action="store_true", help="display-only: rear_left panel <= rear_right source and rear_right <= rear_left")
    p.add_argument("--swap-front-right", action="store_true", help="display-only: front_main panel <= rear_right source and rear_right <= front_main")
    p.add_argument("--write-config", action="store_true")
    return p.parse_args()


def video_nodes() -> list[str]:
    expected = [f"/dev/video{i}" for i in range(8)]
    found = glob.glob("/dev/video*")
    def idx(path: str) -> tuple[int, str]:
        try:
            return (int(Path(path).name.replace("video", "")), path)
        except Exception:
            return (999, path)
    return sorted(set(expected + found), key=idx)


def capture_node(path: str, seconds: float) -> dict[str, Any]:
    result: dict[str, Any] = {
        "device": path,
        "exists": Path(path).exists(),
        "opened": False,
        "frame_ok": False,
        "width": None,
        "height": None,
        "frames_read": 0,
        "error": "",
        "image_path": None,
    }
    if cv2 is None or np is None:
        result["error"] = "cv2_or_numpy_unavailable"
        return result
    frame = None
    cap = None
    try:
        cap = cv2.VideoCapture(path, cv2.CAP_V4L2)
        result["opened"] = bool(cap.isOpened())
        if not cap.isOpened():
            result["error"] = "open_failed"
            return result
        deadline = time.monotonic() + max(0.3, min(float(seconds), 2.0))
        while time.monotonic() < deadline and result["frames_read"] < 12:
            ok, img = cap.read()
            if ok and img is not None:
                frame = img
                result["frame_ok"] = True
                result["frames_read"] += 1
            else:
                time.sleep(0.03)
        if frame is not None:
            h, w = frame.shape[:2]
            result["width"] = int(w)
            result["height"] = int(h)
            return result | {"frame": frame}
        result["error"] = "no_frame_from_capture"
        return result
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result
    finally:
        try:
            if cap is not None:
                cap.release()
        except Exception:
            pass


def placeholder(label: str, detail: str, size: tuple[int, int] = (640, 360)) -> Any:
    img = np.zeros((size[1], size[0], 3), dtype=np.uint8)
    img[:] = (20, 12, 5)
    cv2.rectangle(img, (0, 0), (size[0] - 1, size[1] - 1), (238, 211, 34), 2)
    cv2.putText(img, label, (28, 74), cv2.FONT_HERSHEY_DUPLEX, 0.9, (238, 211, 34), 2, cv2.LINE_AA)
    cv2.putText(img, detail[:64], (28, 130), cv2.FONT_HERSHEY_DUPLEX, 0.55, (184, 163, 103), 1, cv2.LINE_AA)
    cv2.putText(img, "NO ROLE AUTO-DETECTED", (28, 310), cv2.FONT_HERSHEY_DUPLEX, 0.55, (148, 163, 184), 1, cv2.LINE_AA)
    return img


def annotate_frame(frame: Any, item: dict[str, Any], stamp: str) -> Any:
    img = frame.copy()
    h, w = img.shape[:2]
    scale = 900 / max(1, w)
    if scale < 1.0:
        img = cv2.resize(img, (int(w * scale), int(h * scale)))
    overlay = img.copy()
    cv2.rectangle(overlay, (0, 0), (img.shape[1], 92), (5, 11, 20), -1)
    cv2.addWeighted(overlay, 0.72, img, 0.28, 0, img)
    text = f"{item['device']}  frame={'OK' if item.get('frame_ok') else 'FAIL'}  {item.get('width')}x{item.get('height')}  {stamp}"
    cv2.putText(img, text[:100], (20, 38), cv2.FONT_HERSHEY_DUPLEX, 0.58, (229, 242, 255), 1, cv2.LINE_AA)
    cv2.putText(img, "Human must assign: front_main / rear_left / rear_right / flip / rotate", (20, 72), cv2.FONT_HERSHEY_DUPLEX, 0.48, (34, 211, 238), 1, cv2.LINE_AA)
    return img


def make_contact_sheet(items: list[dict[str, Any]], out: Path, stamp: str) -> None:
    thumbs = []
    for item in items:
        frame = item.pop("frame", None)
        if frame is None:
            img = placeholder(item["device"], item.get("error") or "not opened")
        else:
            img = annotate_frame(frame, item, stamp)
        h, w = img.shape[:2]
        thumb = cv2.resize(img, (640, 360))
        thumbs.append(thumb)
    cols = 2 if len(thumbs) <= 4 else 3
    rows = (len(thumbs) + cols - 1) // cols
    sheet = np.zeros((rows * 410 + 70, cols * 680 + 30, 3), dtype=np.uint8)
    sheet[:] = (20, 11, 5)
    cv2.putText(sheet, "VisionGuard Helmet Camera Rebind Contact Sheet", (28, 46), cv2.FONT_HERSHEY_DUPLEX, 0.9, (34, 211, 238), 2, cv2.LINE_AA)
    for i, thumb in enumerate(thumbs):
        row, col = divmod(i, cols)
        x = 20 + col * 680
        y = 70 + row * 410
        sheet[y:y+360, x:x+640] = thumb
        cv2.rectangle(sheet, (x, y), (x+640, y+360), (56, 189, 248), 2)
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), sheet)


def update_config(args: argparse.Namespace, scanned: list[dict[str, Any]]) -> Path | None:
    if not args.write_config:
        return None
    cfg = load_config()
    cfg.setdefault("camera", {})
    cfg.setdefault("display_mapping", {})
    cfg.setdefault("camera_current_binding", {})
    selected = {
        "front_main": args.front or (cfg.get("camera", {}).get("front_main", {}) or {}).get("device", "/dev/video0"),
        "rear_left": args.rear_left or (cfg.get("camera", {}).get("rear_left", {}) or {}).get("device", "/dev/video2"),
        "rear_right": args.rear_right or (cfg.get("camera", {}).get("rear_right", {}) or {}).get("device", "/dev/video4"),
    }
    for role, device in selected.items():
        item = cfg["camera"].setdefault(role, {})
        item["device"] = str(device)
        item["role"] = role
        item["verified_by_human"] = bool(args.front and args.rear_left and args.rear_right) or bool(item.get("verified_by_human", False))
        item.setdefault("note", "Display transform only; raw adapter code is unchanged.")
    cfg["camera"]["front_main"]["rotate_deg"] = int(args.rotate_front)
    cfg["camera"]["rear_left"]["rotate_deg"] = int(args.rotate_rear_left)
    cfg["camera"]["rear_right"]["rotate_deg"] = int(args.rotate_rear_right)
    if args.flip_front_h:
        cfg["camera"]["front_main"]["flip_horizontal"] = True
    if args.flip_rear_left_h:
        cfg["camera"]["rear_left"]["flip_horizontal"] = True
    if args.flip_rear_right_h:
        cfg["camera"]["rear_right"]["flip_horizontal"] = True
    if args.flip_front_v:
        cfg["camera"]["front_main"]["flip_vertical"] = True
    if args.flip_rear_left_v:
        cfg["camera"]["rear_left"]["flip_vertical"] = True
    if args.flip_rear_right_v:
        cfg["camera"]["rear_right"]["flip_vertical"] = True
    cfg["camera_current_binding"] = {
        "enabled": True,
        "source": "helmet_camera_rebind_wizard",
        "front_main_device": str(selected["front_main"]),
        "rear_left_device": str(selected["rear_left"]),
        "rear_right_device": str(selected["rear_right"]),
        "verified_by_human": bool(args.front and args.rear_left and args.rear_right),
        "note": "Physical USB topology changed after helmet mounting. These bindings are display-layer and runtime input hints.",
    }
    panels = {"front_main": "front_main", "rear_left": "rear_left", "rear_right": "rear_right"}
    if args.swap_left_right:
        panels["rear_left"], panels["rear_right"] = "rear_right", "rear_left"
    if args.swap_front_right:
        panels["front_main"], panels["rear_right"] = "rear_right", "front_main"
    cfg["display_mapping"] = {
        "enabled": True,
        "note": "Display-only mapping for helmet-mounted UI. Raw device mapping is unchanged.",
        "camera_panels": panels,
    }
    backup = save_config(cfg)
    return backup


def main() -> int:
    args = parse_args()
    if cv2 is None or np is None:
        print("HELMET_CAMERA_REBIND_FAIL reason=cv2_or_numpy_unavailable")
        return 1
    ensure_dirs()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = ts()
    items = []
    for node in video_nodes():
        items.append(capture_node(node, args.seconds))
    contact = OUT_DIR / f"camera_rebind_contact_sheet_{stamp}.png"
    make_contact_sheet(items, contact, stamp)
    backup = update_config(args, items)
    serializable = [{k: v for k, v in item.items() if k != "frame"} for item in items]
    ok_nodes = [item["device"] for item in serializable if item.get("frame_ok")]
    report = {
        "timestamp": iso_now(),
        "generated_by": "visionguard_helmet_camera_rebind_wizard.py",
        "status": "PASS" if ok_nodes else "WARN",
        "contact_sheet": str(contact),
        "nodes_scanned": serializable,
        "frame_ok_devices": ok_nodes,
        "write_config": bool(args.write_config),
        "config_path": str(CONFIG_PATH),
        "config_backup": str(backup) if backup else None,
        "requested_binding": {
            "front_main": args.front,
            "rear_left": args.rear_left,
            "rear_right": args.rear_right,
            "swap_left_right": bool(args.swap_left_right),
            "swap_front_right": bool(args.swap_front_right),
        },
        "notes": [
            "No camera role is auto-detected. Use the contact sheet for human assignment.",
            "This tool does not modify camera adapter code or raw capture logic.",
        ],
    }
    json_path = OUT_DIR / f"camera_rebind_{stamp}.json"
    md_path = OUT_DIR / f"camera_rebind_{stamp}.md"
    write_json(json_path, report)
    checklist = [
        f"- contact_sheet: `{contact}`",
        "- Human checklist:",
        "  - Which device is front_main?",
        "  - Which device is rear_left?",
        "  - Which device is rear_right?",
        "  - Any horizontal/vertical flip or 90/180/270 rotation needed?",
        "- Example write:",
        "  `.venv/bin/python scripts/visionguard_helmet_camera_rebind_wizard.py --front /dev/videoX --rear-left /dev/videoY --rear-right /dev/videoZ --flip-rear-left-h --write-config`",
    ]
    write_md(md_path, "VisionGuard Helmet Camera Rebind Wizard", report, checklist)
    print(f"HELMET_CAMERA_REBIND_{report['status']} contact_sheet={contact} json={json_path} md={md_path}")
    print("FRAME_OK_DEVICES=" + ",".join(ok_nodes))
    if args.write_config:
        print(f"CONFIG_UPDATED path={CONFIG_PATH} backup={backup}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
