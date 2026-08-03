#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.runtime.rc8_async_pipeline import INT8_MODEL, FP_MODEL, _select_openvino_device  # noqa: E402
from visionguard.ui.rc12_product_pages import draw_detection_box, summarize_detections_cn  # noqa: E402
from visionguard.yolo.openvino_yolo import OpenVINOYOLO  # noqa: E402


ALLOWED = ["person", "car", "truck", "bus", "bicycle", "motorcycle", "traffic light", "stop sign"]


def main() -> int:
    ap = argparse.ArgumentParser(description="VisionGuard RC12 YOLO/OpenVINO live bbox debug")
    ap.add_argument("--seconds", type=float, default=20.0)
    ap.add_argument("--threshold", type=float, default=0.20)
    ap.add_argument("--device", default="NPU")
    ap.add_argument("--camera", default="/dev/video4")
    ap.add_argument("--model", default="")
    ap.add_argument("--input-size", type=int, default=640)
    args = ap.parse_args()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = ROOT / "reports" / "yolo" / "live_debug"
    out_dir.mkdir(parents=True, exist_ok=True)

    cv2 = _import_cv2()
    cap = _open_camera(cv2, args.camera)
    selected_device, devices, device_note = _select_openvino_device(args.device)
    model = _choose_model(args.model)
    yolo = OpenVINOYOLO(
        {
            "mode": "real",
            "model": str(model),
            "device": selected_device,
            "input_size": args.input_size,
            "conf": args.threshold,
            "iou": 0.45,
            "allowed_classes": ALLOWED,
        },
        mock=False,
    )

    records: list[dict[str, Any]] = []
    last_overlay = None
    frame_count = 0
    infer_count = 0
    start = time.monotonic()
    last_print = start
    status = "PASS"
    reason = "LIVE_DEBUG_COMPLETED"

    try:
        yolo.load()
        while time.monotonic() - start < max(0.1, args.seconds):
            ok, frame = cap.read()
            now = time.monotonic()
            frame_count += 1 if ok and frame is not None else 0
            row: dict[str, Any] = {
                "elapsed_s": round(now - start, 3),
                "frame_ok": bool(ok and frame is not None),
                "camera_fps": round(frame_count / max(now - start, 1e-6), 2),
                "infer_fps": round(infer_count / max(now - start, 1e-6), 2),
                "device": selected_device,
                "model_path": str(model),
                "threshold": args.threshold,
                "class_filter": ALLOWED,
                "input_shape": yolo.input_shape,
                "output_shape": yolo.output_shape,
            }
            if not ok or frame is None:
                row.update({"latency_ms": None, "raw_detections_count": 0, "filtered_detections_count": 0, "detections": []})
                records.append(row)
                time.sleep(0.02)
                continue
            detections = yolo.infer(frame)
            infer_count += 1
            det_rows = [_det_to_dict(det) for det in detections]
            overlay = frame.copy()
            for det in det_rows:
                draw_detection_box(overlay, det)
            summary, lines = summarize_detections_cn(det_rows, frame.shape[1], frame.shape[0])
            cv2.putText(overlay, summary.encode("ascii", "ignore").decode("ascii") or "YOLO live debug", (12, frame.shape[0] - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 248, 255), 2, cv2.LINE_AA)
            last_overlay = overlay
            row.update(
                {
                    "latency_ms": getattr(yolo, "last_inference_ms", None),
                    "total_latency_ms": getattr(yolo, "last_total_ms", None),
                    "raw_detections_count": getattr(yolo, "last_raw_rows_count", 0),
                    "candidate_detections_count": getattr(yolo, "last_candidate_count", 0),
                    "filtered_detections_count": len(det_rows),
                    "preprocess": getattr(yolo, "last_preprocess", {}),
                    "summary_cn": summary,
                    "target_list_cn": lines,
                    "detections": det_rows,
                }
            )
            records.append(row)
            if now - last_print >= 1.0:
                last_print = now
                print(
                    "YOLO_LIVE_DEBUG "
                    f"frame_ok={row['frame_ok']} camera_fps={row['camera_fps']} infer_fps={row['infer_fps']} "
                    f"latency_ms={row['latency_ms']} raw={row['raw_detections_count']} filtered={row['filtered_detections_count']}"
                )
    except Exception as exc:
        status = "WARN"
        reason = f"LIVE_DEBUG_FAILED:{type(exc).__name__}:{exc}"
    finally:
        try:
            cap.release()
        except Exception:
            pass

    if last_overlay is None:
        last_overlay = _placeholder(cv2, reason)

    png = out_dir / f"yolo_live_debug_{ts}.png"
    js = out_dir / f"yolo_live_debug_{ts}.json"
    md = out_dir / f"yolo_live_debug_{ts}.md"
    cv2.imwrite(str(png), last_overlay)
    latest = records[-1] if records else {}
    data = {
        "timestamp": ts,
        "status": status,
        "reason": reason,
        "camera": args.camera,
        "model_path": str(model),
        "device_requested": args.device,
        "device_selected": selected_device,
        "available_devices": devices,
        "device_note": device_note,
        "threshold": args.threshold,
        "class_filter": ALLOWED,
        "input_shape": getattr(yolo, "input_shape", "unknown"),
        "output_shape": getattr(yolo, "output_shape", "unknown"),
        "preprocess": latest.get("preprocess", {}),
        "camera_fps": latest.get("camera_fps"),
        "infer_fps": latest.get("infer_fps"),
        "latency_ms": latest.get("latency_ms"),
        "raw_detections_count": latest.get("raw_detections_count", 0),
        "candidate_detections_count": latest.get("candidate_detections_count", 0),
        "filtered_detections_count": latest.get("filtered_detections_count", 0),
        "detections": latest.get("detections", []),
        "records_tail": records[-20:],
        "overlay_png": str(png),
        "truthfulness": "live camera inference only; no fake detections",
    }
    js.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    md.write_text(_md(data), encoding="utf-8")
    print(f"yolo_live_debug_json={js}")
    print(f"yolo_live_debug_md={md}")
    print(f"yolo_live_debug_png={png}")
    print(f"YOLO_LIVE_DEBUG_{status}")
    return 0 if status == "PASS" else 1


def _choose_model(model_arg: str) -> Path:
    if model_arg:
        p = Path(model_arg)
        return p if p.is_absolute() else ROOT / p
    if INT8_MODEL.exists():
        return ROOT / INT8_MODEL if not INT8_MODEL.is_absolute() else INT8_MODEL
    return ROOT / FP_MODEL if not FP_MODEL.is_absolute() else FP_MODEL


def _open_camera(cv2: Any, device: str) -> Any:
    cap = None
    if hasattr(cv2, "CAP_V4L2"):
        cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
    if cap is None or not cap.isOpened():
        try:
            if cap is not None:
                cap.release()
        except Exception:
            pass
        cap = cv2.VideoCapture(device)
    if cap is None or not cap.isOpened():
        raise RuntimeError(f"camera_open_failed:{device}")
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)
    if hasattr(cv2, "CAP_PROP_BUFFERSIZE"):
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


def _det_to_dict(det: Any) -> dict[str, Any]:
    return {
        "class_id": getattr(det, "class_id", None),
        "class_name": getattr(det, "class_name", "object"),
        "score": round(float(getattr(det, "confidence", 0.0) or 0.0), 4),
        "confidence": round(float(getattr(det, "confidence", 0.0) or 0.0), 4),
        "bbox_frame": [round(float(getattr(det, name, 0.0) or 0.0), 2) for name in ("x1", "y1", "x2", "y2")],
        "bbox": [round(float(getattr(det, name, 0.0) or 0.0), 2) for name in ("x1", "y1", "x2", "y2")],
        "bbox_format": "xyxy_frame",
    }


def _placeholder(cv2: Any, text: str) -> Any:
    import numpy as np

    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    cv2.putText(img, "YOLO LIVE DEBUG", (80, 260), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (240, 248, 255), 4)
    cv2.putText(img, text[:80], (80, 340), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (80, 200, 255), 2)
    return img


def _md(data: dict[str, Any]) -> str:
    return "\n".join(
        [
            "# YOLO Live Debug",
            "",
            f"- status: `{data['status']}`",
            f"- reason: `{data['reason']}`",
            f"- camera: `{data['camera']}`",
            f"- model_path: `{data['model_path']}`",
            f"- device: `{data['device_selected']}`",
            f"- threshold: `{data['threshold']}`",
            f"- camera_fps: `{data.get('camera_fps')}`",
            f"- infer_fps: `{data.get('infer_fps')}`",
            f"- latency_ms: `{data.get('latency_ms')}`",
            f"- raw_detections_count: `{data.get('raw_detections_count')}`",
            f"- candidate_detections_count: `{data.get('candidate_detections_count')}`",
            f"- filtered_detections_count: `{data.get('filtered_detections_count')}`",
            f"- input_shape: `{data.get('input_shape')}`",
            f"- output_shape: `{data.get('output_shape')}`",
            f"- preprocess: `{data.get('preprocess')}`",
            f"- overlay_png: `{data.get('overlay_png')}`",
            "- truthfulness: `live camera inference only; no fake detections`",
            "",
        ]
    )


def _import_cv2() -> Any:
    try:
        import cv2
    except Exception as exc:
        raise RuntimeError("opencv-python is required") from exc
    return cv2


if __name__ == "__main__":
    raise SystemExit(main())
