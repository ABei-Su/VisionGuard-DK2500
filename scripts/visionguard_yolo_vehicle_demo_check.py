#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.runtime.rc8_async_pipeline import INT8_MODEL, FP_MODEL, _select_openvino_device  # noqa: E402
from visionguard.ui.rc12_product_pages import draw_detection_box, summarize_detections_cn  # noqa: E402
from visionguard.yolo.openvino_yolo import OpenVINOYOLO  # noqa: E402


ALLOWED = ["person", "car", "truck", "bus", "bicycle", "motorcycle", "traffic light", "stop sign"]
VEHICLE = {"car", "truck", "bus", "bicycle", "motorcycle"}


def main() -> int:
    ap = argparse.ArgumentParser(description="Run YOLO/OpenVINO on local vehicle demo images only")
    ap.add_argument("--image", default="", help="Optional local image path, e.g. assets/yolo_demo/car_demo.jpg")
    ap.add_argument("--threshold", type=float, default=0.20)
    ap.add_argument("--device", default="NPU")
    ap.add_argument("--model", default="")
    args = ap.parse_args()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = ROOT / "reports" / "yolo" / "vehicle_demo"
    out_dir.mkdir(parents=True, exist_ok=True)
    (ROOT / "assets" / "yolo_demo").mkdir(parents=True, exist_ok=True)

    cv2 = _import_cv2()
    images = _image_list(args.image)
    selected_device, devices, device_note = _select_openvino_device(args.device)
    model = _choose_model(args.model)
    png = out_dir / f"vehicle_demo_{ts}.png"
    js = out_dir / f"vehicle_demo_{ts}.json"
    md = out_dir / f"vehicle_demo_{ts}.md"

    if not images:
        data = {
            "timestamp": ts,
            "status": "WARN",
            "reason": "NO_LOCAL_DEMO_IMAGE",
            "expected_images": ["assets/yolo_demo/car_demo.jpg", "assets/yolo_demo/vehicle_demo_*.jpg"],
            "downloaded": False,
            "truthfulness": "No vehicle was fabricated. Add a local demo image and rerun.",
            "json": str(js),
            "md": str(md),
        }
        placeholder = _placeholder(cv2, "No local vehicle demo image")
        cv2.imwrite(str(png), placeholder)
        data["overlay_png"] = str(png)
        js.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        md.write_text(_md(data), encoding="utf-8")
        print(f"vehicle_demo_json={js}")
        print(f"vehicle_demo_md={md}")
        print(f"vehicle_demo_png={png}")
        print("YOLO_VEHICLE_DEMO_WARN")
        return 0

    status = "PASS"
    reason = "LOCAL_DEMO_IMAGE_INFERRED"
    detections_all: list[dict[str, Any]] = []
    overlay = None
    try:
        yolo = OpenVINOYOLO(
            {
                "mode": "real",
                "model": str(model),
                "device": selected_device,
                "input_size": 640,
                "conf": args.threshold,
                "iou": 0.45,
                "allowed_classes": ALLOWED,
            },
            mock=False,
        )
        yolo.load()
        image_path = images[0]
        frame = cv2.imread(str(image_path))
        if frame is None:
            raise RuntimeError(f"image_decode_failed:{image_path}")
        detections = yolo.infer(frame)
        rows = [_det_to_dict(det, image_path) for det in detections]
        detections_all.extend(rows)
        overlay = frame.copy()
        for det in rows:
            draw_detection_box(overlay, det)
        summary, _ = summarize_detections_cn(rows, frame.shape[1], frame.shape[0])
        cv2.putText(overlay, "DEMO IMAGE - NOT LIVE CAMERA", (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (60, 220, 255), 2, cv2.LINE_AA)
        cv2.putText(overlay, summary.encode("ascii", "ignore").decode("ascii") or "vehicle demo", (12, frame.shape[0] - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 248, 255), 2, cv2.LINE_AA)
        if not any(str(d.get("class_name", "")).lower() in VEHICLE for d in rows):
            status = "WARN"
            reason = "NO_VEHICLE_CLASS_DETECTED_IN_LOCAL_IMAGE"
    except Exception as exc:
        status = "WARN"
        reason = f"VEHICLE_DEMO_FAILED:{type(exc).__name__}:{exc}"
        overlay = _placeholder(cv2, reason)

    cv2.imwrite(str(png), overlay if overlay is not None else _placeholder(cv2, reason))
    data = {
        "timestamp": ts,
        "status": status,
        "reason": reason,
        "image": str(images[0]) if images else None,
        "runtime": "OpenVINO",
        "model_path": str(model),
        "device_requested": args.device,
        "device_selected": selected_device,
        "available_devices": devices,
        "device_note": device_note,
        "threshold": args.threshold,
        "class_filter": ALLOWED,
        "detections": detections_all,
        "vehicle_count": sum(1 for d in detections_all if str(d.get("class_name", "")).lower() in VEHICLE),
        "overlay_png": str(png),
        "downloaded": False,
        "truthfulness": "local demo image only; not live front_main camera evidence",
    }
    js.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    md.write_text(_md(data), encoding="utf-8")
    print(f"vehicle_demo_json={js}")
    print(f"vehicle_demo_md={md}")
    print(f"vehicle_demo_png={png}")
    print(f"YOLO_VEHICLE_DEMO_{status}")
    return 0


def _image_list(image_arg: str) -> list[Path]:
    if image_arg:
        p = Path(image_arg)
        p = p if p.is_absolute() else ROOT / p
        return [p] if p.exists() else []
    base = ROOT / "assets" / "yolo_demo"
    candidates = [base / "car_demo.jpg"]
    candidates.extend(sorted(base.glob("vehicle_demo_*.jpg")))
    candidates.extend(sorted(base.glob("vehicle_demo_*.png")))
    return [p for p in candidates if p.exists()]


def _choose_model(model_arg: str) -> Path:
    if model_arg:
        p = Path(model_arg)
        return p if p.is_absolute() else ROOT / p
    if INT8_MODEL.exists():
        return ROOT / INT8_MODEL if not INT8_MODEL.is_absolute() else INT8_MODEL
    return ROOT / FP_MODEL if not FP_MODEL.is_absolute() else FP_MODEL


def _det_to_dict(det: Any, image_path: Path) -> dict[str, Any]:
    return {
        "source_image": str(image_path),
        "class_id": getattr(det, "class_id", None),
        "class_name": getattr(det, "class_name", "object"),
        "confidence": round(float(getattr(det, "confidence", 0.0) or 0.0), 4),
        "score": round(float(getattr(det, "confidence", 0.0) or 0.0), 4),
        "bbox": [round(float(getattr(det, name, 0.0) or 0.0), 2) for name in ("x1", "y1", "x2", "y2")],
        "bbox_format": "xyxy_frame",
    }


def _placeholder(cv2: Any, text: str) -> Any:
    import numpy as np

    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    cv2.putText(img, "YOLO VEHICLE DEMO", (80, 260), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (240, 248, 255), 4)
    cv2.putText(img, text[:90], (80, 340), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (80, 200, 255), 2)
    cv2.putText(img, "Local image only - no download - no fake vehicle", (80, 400), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (80, 200, 255), 2)
    return img


def _md(data: dict[str, Any]) -> str:
    return "\n".join(
        [
            "# YOLO Vehicle Demo Check",
            "",
            f"- status: `{data['status']}`",
            f"- reason: `{data['reason']}`",
            f"- image: `{data.get('image')}`",
            f"- model_path: `{data.get('model_path')}`",
            f"- device: `{data.get('device_selected')}`",
            f"- threshold: `{data.get('threshold')}`",
            f"- vehicle_count: `{data.get('vehicle_count', 0)}`",
            f"- overlay_png: `{data.get('overlay_png')}`",
            f"- downloaded: `{data.get('downloaded')}`",
            f"- truthfulness: `{data.get('truthfulness')}`",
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
