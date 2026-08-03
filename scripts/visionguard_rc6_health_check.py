#!/usr/bin/env python3
"""RC6 indoor health check for cameras, LiDAR, H30, and G60.

This script is diagnostic only. It does not run RC6 fusion and does not send
configuration commands to H30 or G60.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.gnss.g60_adapter import DEFAULT_G60_BAUD, DEFAULT_G60_PORT, G60Adapter
from visionguard.imu.h30_adapter import DEFAULT_H30_YIS_BAUD, DEFAULT_H30_YIS_PORT, H30PoseAdapter, pose_from_frame
from visionguard.lidar.tmini_plus import TMiniPlusLidar

DEFAULT_LIDAR_PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"


def main() -> int:
    parser = argparse.ArgumentParser(description="Check RC6 indoor hardware/software health without running fusion.")
    parser.add_argument("--front", default="/dev/video0")
    parser.add_argument("--left", default="/dev/video2")
    parser.add_argument("--right", default="/dev/video4")
    parser.add_argument("--lidar-port", default=DEFAULT_LIDAR_PORT)
    parser.add_argument("--lidar-baud", type=int, default=230400)
    parser.add_argument("--h30-port", default=DEFAULT_H30_YIS_PORT)
    parser.add_argument("--h30-baud", type=int, default=DEFAULT_H30_YIS_BAUD)
    parser.add_argument("--g60-port", default=DEFAULT_G60_PORT)
    parser.add_argument("--g60-baud", type=int, default=DEFAULT_G60_BAUD)
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--check-yolo", action="store_true")
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    result: dict[str, Any] = {
        "imports": {}, "cameras": {}, "lidar": {}, "h30": {}, "g60": {}, "yolo": {},
        "warnings": [], "errors": [],
    }
    _check_imports(result)
    result["cameras"] = _check_cameras(args, result)
    result["lidar"] = _check_lidar(args, result)
    result["h30"] = _check_h30(args, result)
    result["g60"] = _check_g60(args, result)
    result["yolo"] = _check_yolo(result) if args.check_yolo else {"checked": False, "ok": None}

    cameras_ok = all(v.get("ok") for v in result["cameras"].values())
    lidar_ok = bool(result["lidar"].get("ok"))
    h30_ok = bool(result["h30"].get("ok"))
    g60_serial_ok = bool(result["g60"].get("serial_ok"))
    yolo_ok = True if not args.check_yolo else bool(result["yolo"].get("ok"))
    result.update({
        "cameras_ok": cameras_ok,
        "lidar_ok": lidar_ok,
        "h30_ok": h30_ok,
        "g60_serial_ok": g60_serial_ok,
        "g60_fix_valid": bool(result["g60"].get("fix_valid")),
        "g60_antenna_status": result["g60"].get("antenna_status", ""),
        "yolo_check_ok": yolo_ok,
    })
    if not result["g60_fix_valid"] and g60_serial_ok:
        result["warnings"].append("G60_NO_FIX indoor is expected and not a health failure")
    if lidar_ok and result["lidar"].get("nearest_mm") not in (None, ""):
        try:
            if float(result["lidar"]["nearest_mm"]) <= 500:
                result["warnings"].append("LiDAR close return detected; indoor DANGER is not a health failure")
        except Exception:
            pass

    if result["errors"] or not (cameras_ok and lidar_ok and h30_ok and g60_serial_ok and yolo_ok):
        status = "RC6_HEALTH_FAIL"
    elif result["warnings"]:
        status = "RC6_HEALTH_WARN"
    else:
        status = "RC6_HEALTH_PASS"
    result["status"] = status

    if args.out:
        out = Path(args.out)
        if not out.is_absolute():
            out = ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"status={status}")
    print(f"cameras_ok={cameras_ok} lidar_ok={lidar_ok} h30_ok={h30_ok} g60_serial_ok={g60_serial_ok} g60_fix_valid={result['g60_fix_valid']}")
    print(f"g60_antenna_status={result['g60_antenna_status']}")
    print(f"warnings={len(result['warnings'])} errors={len(result['errors'])}")
    for warning in result["warnings"]:
        print(f"WARN {warning}")
    for error in result["errors"]:
        print(f"ERROR {error}")
    return 0 if status != "RC6_HEALTH_FAIL" else 1


def _check_imports(result: dict[str, Any]) -> None:
    for name in ("cv2", "serial", "numpy", "openvino"):
        try:
            module = __import__(name)
            result["imports"][name] = {"ok": True, "version": getattr(module, "__version__", "")}
        except Exception as exc:
            result["imports"][name] = {"ok": False, "error": str(exc)}
            if name in ("cv2", "serial", "numpy"):
                result["warnings"].append(f"import {name} failed: {exc}")


def _check_cameras(args: argparse.Namespace, result: dict[str, Any]) -> dict[str, Any]:
    try:
        import cv2
    except Exception as exc:
        result["errors"].append(f"cv2 import failed for camera check: {exc}")
        return {}
    cameras = {"front_main": args.front, "rear_left": args.left, "rear_right": args.right}
    out: dict[str, Any] = {}
    for name, dev in cameras.items():
        cap = None
        frames = 0
        try:
            cap = cv2.VideoCapture(dev)
            if not cap.isOpened():
                raise RuntimeError("open failed")
            for _ in range(20):
                ok, _frame = cap.read()
                if ok:
                    frames += 1
                if frames >= 5:
                    break
            width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
            height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
            fps = cap.get(cv2.CAP_PROP_FPS)
            out[name] = {"device": dev, "ok": frames >= 5, "frames_read": frames, "width": width, "height": height, "fps": fps}
            if frames < 5:
                result["errors"].append(f"camera {name} read only {frames} frames")
        except Exception as exc:
            out[name] = {"device": dev, "ok": False, "error": str(exc)}
            result["errors"].append(f"camera {name} failed: {exc}")
        finally:
            if cap is not None:
                cap.release()
    return out


def _check_lidar(args: argparse.Namespace, result: dict[str, Any]) -> dict[str, Any]:
    lidar = TMiniPlusLidar(port=args.lidar_port, baud=args.lidar_baud, mode="real", timeout=0.02, max_distance_m=12.0, history_size=1)
    summary = None
    start = time.time()
    try:
        lidar.open()
        while time.time() - start < max(1.0, args.seconds):
            scan = lidar.read_scan()
            if scan.points:
                summary = lidar.summarize_scan(scan)
            time.sleep(0.02)
        ok = lidar.packets_received > 0 and lidar.points_received > 0
        if not ok:
            result["errors"].append("LiDAR packets/points are zero")
        return {
            "ok": ok,
            "packets": lidar.packets_received,
            "points": lidar.points_received,
            "bytes": lidar.bytes_received,
            "nearest_mm": _mm(summary.nearest_distance_m if summary else None),
            "front_mm": _mm(summary.front_min_m if summary else None),
            "left_mm": _mm(summary.left_min_m if summary else None),
            "right_mm": _mm(summary.right_min_m if summary else None),
            "back_mm": _mm(summary.rear_min_m if summary else None),
        }
    except Exception as exc:
        result["errors"].append(f"LiDAR failed: {exc}")
        return {"ok": False, "error": str(exc)}
    finally:
        lidar.close()


def _check_h30(args: argparse.Namespace, result: dict[str, Any]) -> dict[str, Any]:
    adapter = H30PoseAdapter(port=args.h30_port, baud=args.h30_baud, timeout=0.01)
    frames = valid = 0
    last = None
    start = time.time()
    try:
        adapter.open()
        time.sleep(0.2)
        adapter.reset_input_buffer()
        while time.time() - start < max(1.0, args.seconds):
            raw_frames = adapter.reader.read_frames(1, timeout_s=0.03, chunk_size=67)
            if not raw_frames:
                continue
            pose = pose_from_frame(raw_frames[-1])
            frames += 1
            last = pose
            if pose.valid:
                valid += 1
        valid_rate = valid / frames if frames else 0.0
        ok = valid_rate >= 0.95
        if not ok:
            result["errors"].append(f"H30 valid_rate too low: {valid_rate:.3f}")
        return {
            "ok": ok,
            "frames": frames,
            "valid_frames": valid,
            "valid_rate": valid_rate,
            "pitch_deg": _num(last.pitch_deg if last else None),
            "roll_deg": _num(last.roll_deg if last else None),
            "yaw_deg": _num(last.yaw_deg if last else None),
            "accel_norm": _num(last.accel_norm if last else None),
            "quat_norm": _num(last.quat_norm if last else None),
        }
    except Exception as exc:
        result["errors"].append(f"H30 failed: {exc}")
        return {"ok": False, "error": str(exc)}
    finally:
        adapter.close()


def _check_g60(args: argparse.Namespace, result: dict[str, Any]) -> dict[str, Any]:
    adapter = G60Adapter(port=args.g60_port, baud=args.g60_baud, timeout=0.05)
    state = None
    start = time.time()
    try:
        adapter.open()
        while time.time() - start < max(1.0, args.seconds):
            state = adapter.read_state(max_lines=16)
            time.sleep(0.05)
        serial_ok = state is not None and state.serial_opened
        if not serial_ok:
            result["errors"].append("G60 serial opened but no readable state")
        return {
            "serial_ok": serial_ok,
            "status": state.status_text if state else "G60_NO_DATA",
            "fix_valid": bool(state.fix_valid) if state else False,
            "fix_quality": state.fix_quality if state else None,
            "rmc_status": state.rmc_status if state else "",
            "num_satellites": state.num_satellites if state else None,
            "satellites_in_view": state.satellites_in_view if state else None,
            "antenna_status": state.antenna_status if state else "",
            "checksum_ok_count": state.checksum_ok_count if state else 0,
            "checksum_fail_count": state.checksum_fail_count if state else 0,
        }
    except Exception as exc:
        result["errors"].append(f"G60 failed: {exc}")
        return {"serial_ok": False, "error": str(exc)}
    finally:
        adapter.close()


def _check_yolo(result: dict[str, Any]) -> dict[str, Any]:
    model = ROOT / "models/yolov8n_openvino_int8_rc2/yolov8n_int8.xml"
    fallback = ROOT / "models/yolov8n_openvino_model/yolov8n.xml"
    selected = model if model.exists() else fallback
    try:
        from openvino.runtime import Core
        core = Core()
        devices = list(core.available_devices)
        ok = selected.exists()
        return {"checked": True, "ok": ok, "model": str(selected), "available_devices": devices}
    except Exception as exc:
        result["warnings"].append(f"YOLO/OpenVINO check failed: {exc}")
        return {"checked": True, "ok": False, "error": str(exc)}


def _mm(value_m: float | None) -> float | None:
    return None if value_m is None else round(float(value_m) * 1000.0, 1)


def _num(value: Any) -> float | None:
    if value is None:
        return None
    try:
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return None
        return round(float(value), 6)
    except Exception:
        return None


if __name__ == "__main__":
    raise SystemExit(main())
