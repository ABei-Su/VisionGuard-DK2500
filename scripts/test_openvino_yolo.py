#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from visionguard.config import load_config, setup_logging


LOGGER = logging.getLogger("test_openvino_yolo")
WINDOW_NAME = "VisionGuard OpenVINO YOLO Test"
NO_DISPLAY_MESSAGE = "No DISPLAY detected. Use Remote Desktop terminal for --preview, or run without --preview."

COCO_CLASSES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat", "traffic light",
    "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella", "handbag", "tie", "suitcase", "frisbee",
    "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove", "skateboard", "surfboard",
    "tennis racket", "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
    "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote", "keyboard", "cell phone",
    "microwave", "oven", "toaster", "sink", "refrigerator", "book", "clock", "vase", "scissors", "teddy bear",
    "hair drier", "toothbrush",
]


@dataclass(frozen=True)
class LetterboxMeta:
    orig_width: int
    orig_height: int
    input_width: int
    input_height: int
    ratio: float
    pad_x: int
    pad_y: int


@dataclass(frozen=True)
class YoloDetection:
    class_id: int
    class_name: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a single-camera real OpenVINO YOLO test for VisionGuard.")
    parser.add_argument("--model", default="models/yolov8n.onnx", help="ONNX or OpenVINO IR .xml model path")
    parser.add_argument("--camera", default="front_main", help="Camera config key, e.g. front_main/rear_left/rear_right")
    parser.add_argument("--device", default="CPU", help="OpenVINO device, e.g. CPU/GPU/NPU/AUTO")
    parser.add_argument("--frames", type=int, default=30, help="Number of frames to process")
    parser.add_argument("--preview", action="store_true", help="Show live preview window")
    parser.add_argument("--conf", type=float, default=0.25, help="Confidence threshold")
    parser.add_argument("--input-size", type=int, default=640, help="Square YOLO input size")
    parser.add_argument("--output", help="Optional output image path for the last annotated frame")
    parser.add_argument("--allowed-classes", default="", help="Comma-separated class filter, e.g. person,bicycle,car")
    args = parser.parse_args()

    config = load_config()
    setup_logging(config)

    if args.preview and not display_available():
        LOGGER.error(NO_DISPLAY_MESSAGE)
        return 2

    try:
        camera_config = resolve_camera_config(config, args.camera)
        model_path = resolve_project_path(args.model)
        engine = load_openvino_model(model_path, args.device)
        args.allowed_class_set = parse_allowed_classes(args.allowed_classes)
        if args.allowed_class_set:
            LOGGER.info("Allowed classes: %s", ", ".join(sorted(args.allowed_class_set)))
        else:
            LOGGER.info("Allowed classes: all")
        run_camera_inference(args, camera_config, engine)
    except KeyboardInterrupt:
        LOGGER.info("OpenVINO YOLO test stopped by user")
        return 130
    except Exception as exc:
        LOGGER.error("OpenVINO YOLO test failed: %s", exc)
        return 1
    return 0


def parse_allowed_classes(value: str | None) -> set[str]:
    if not value:
        return set()
    return {item.strip() for item in value.split(",") if item.strip()}


def resolve_project_path(path_text: str) -> Path:
    path = Path(path_text)
    if not path.is_absolute():
        path = ROOT / path
    return path


def resolve_camera_config(config: dict[str, Any], camera_name: str) -> dict[str, Any]:
    cameras = config.get("cameras", {})
    if camera_name not in cameras:
        available = ", ".join(sorted(cameras.keys())) or "none"
        raise KeyError(f"Camera config not found: {camera_name}. Available cameras: {available}")
    camera_config = dict(cameras[camera_name])
    camera_config.setdefault("logical_name", camera_name)
    return camera_config


def display_available() -> bool:
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        return False
    return True


def import_openvino_core() -> tuple[Any, Any, str]:
    try:
        import openvino as ov
    except Exception as exc:
        raise RuntimeError("OpenVINO is not installed or cannot be imported. Run: python -m pip install -r requirements-openvino.txt") from exc

    version = getattr(ov, "__version__", "unknown")
    try:
        from openvino import Core
    except Exception:
        try:
            from openvino.runtime import Core
        except Exception as exc:
            raise RuntimeError("OpenVINO Core import failed") from exc
    return ov, Core, version


@dataclass
class OpenVINOEngine:
    core: Any
    compiled_model: Any
    input_layer: Any
    output_layer: Any
    input_shape: str
    output_shape: str


def load_openvino_model(model_path: Path, device: str) -> OpenVINOEngine:
    if not model_path.exists():
        raise FileNotFoundError(f"Model file not found: {model_path}")
    _ov, Core, version = import_openvino_core()
    core = Core()
    available_devices = list(getattr(core, "available_devices", []))

    LOGGER.info("OpenVINO version: %s", version)
    LOGGER.info("OpenVINO available_devices: %s", ", ".join(available_devices) if available_devices else "none")
    LOGGER.info("OpenVINO selected device: %s", device)
    LOGGER.info("OpenVINO model path: %s", model_path)

    model = core.read_model(str(model_path))
    compiled_model = core.compile_model(model, device)
    input_layer = compiled_model.input(0)
    output_layer = compiled_model.output(0)
    input_shape = str(getattr(input_layer, "shape", "unknown"))
    output_shape = str(getattr(output_layer, "shape", "unknown"))
    LOGGER.info("OpenVINO input shape: %s", input_shape)
    LOGGER.info("OpenVINO output shape: %s", output_shape)
    return OpenVINOEngine(core, compiled_model, input_layer, output_layer, input_shape, output_shape)


def run_camera_inference(args: argparse.Namespace, camera_config: dict[str, Any], engine: OpenVINOEngine) -> None:
    cv2 = import_cv2()
    camera_name = str(camera_config.get("logical_name") or args.camera)
    camera_device = str(camera_config.get("device", ""))
    cap = open_real_camera(camera_config)
    LOGGER.info("Camera opened: %s device=%s", camera_name, camera_device)

    last_annotated: np.ndarray | None = None
    try:
        for frame_index in range(max(1, args.frames)):
            ok, frame = cap.read()
            if not ok or frame is None:
                raise RuntimeError(f"Camera read failed: {camera_name} {camera_device}")

            tensor, meta = letterbox(frame, args.input_size)
            t0 = time.perf_counter()
            raw = infer_raw(engine, tensor)
            infer_ms = (time.perf_counter() - t0) * 1000.0
            fps = 1000.0 / infer_ms if infer_ms > 0 else 0.0
            detections = postprocess_yolov8(raw, meta, conf_threshold=args.conf, iou_threshold=0.45, allowed_classes=args.allowed_class_set)
            annotated = draw_detections(frame.copy(), detections)
            last_annotated = annotated

            LOGGER.info(
                "frame=%d inference_ms=%.1f approx_fps=%.2f detections=%d",
                frame_index,
                infer_ms,
                fps,
                len(detections),
            )
            for det in detections:
                LOGGER.info(
                    "  det class=%s conf=%.3f box=(%.0f,%.0f,%.0f,%.0f)",
                    det.class_name,
                    det.confidence,
                    det.x1,
                    det.y1,
                    det.x2,
                    det.y2,
                )

            if args.preview:
                cv2.imshow(WINDOW_NAME, annotated)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    LOGGER.info("Preview exit requested")
                    break
    finally:
        try:
            with suppress_native_stderr():
                cap.release()
        except Exception as exc:
            LOGGER.debug("Ignoring camera release error: %s", exc)
        if args.preview:
            try:
                cv2.destroyAllWindows()
            except Exception as exc:
                LOGGER.debug("Ignoring preview cleanup error: %s", exc)

    if args.output and last_annotated is not None:
        output_path = resolve_project_path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(output_path), last_annotated):
            raise RuntimeError(f"Failed to write output image: {output_path}")
        LOGGER.info("Saved annotated output image: %s", output_path)


def open_real_camera(camera_config: dict[str, Any]) -> Any:
    cv2 = import_cv2()
    device = str(camera_config.get("device", ""))
    if not device:
        raise ValueError("Camera config has no device")
    source: int | str = int(device) if device.isdigit() else device
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        raise RuntimeError(f"Camera cannot be opened: {device}")

    fourcc = str(camera_config.get("fourcc", "MJPG")).upper()
    if len(fourcc) >= 4:
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*fourcc[:4]))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, int(camera_config.get("width", 640)))
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, int(camera_config.get("height", 480)))
    cap.set(cv2.CAP_PROP_FPS, float(camera_config.get("fps", 30)))
    return cap


def letterbox(frame: np.ndarray, input_size: int | tuple[int, int] = 640) -> tuple[np.ndarray, LetterboxMeta]:
    cv2 = import_cv2()
    if isinstance(input_size, tuple):
        input_width, input_height = int(input_size[0]), int(input_size[1])
    else:
        input_width = input_height = int(input_size)

    orig_height, orig_width = frame.shape[:2]
    ratio = min(input_width / max(1, orig_width), input_height / max(1, orig_height))
    new_width = max(1, int(round(orig_width * ratio)))
    new_height = max(1, int(round(orig_height * ratio)))
    resized = cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_LINEAR)

    canvas = np.full((input_height, input_width, 3), 114, dtype=np.uint8)
    pad_x = (input_width - new_width) // 2
    pad_y = (input_height - new_height) // 2
    canvas[pad_y : pad_y + new_height, pad_x : pad_x + new_width] = resized

    rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
    tensor = rgb.transpose(2, 0, 1)[None].astype(np.float32) / 255.0
    meta = LetterboxMeta(orig_width, orig_height, input_width, input_height, ratio, pad_x, pad_y)
    return tensor, meta


def infer_raw(engine: OpenVINOEngine, tensor: np.ndarray) -> np.ndarray:
    outputs = engine.compiled_model([tensor])
    if hasattr(outputs, "__getitem__"):
        try:
            return np.asarray(outputs[engine.output_layer])
        except Exception:
            pass
        try:
            return np.asarray(outputs[0])
        except Exception:
            pass
    if hasattr(outputs, "values"):
        values = list(outputs.values())
        if values:
            return np.asarray(values[0])
    if isinstance(outputs, (list, tuple)):
        return np.asarray(outputs[0])
    return np.asarray(outputs)


def normalize_yolo_output(raw: np.ndarray) -> np.ndarray | None:
    array = np.asarray(raw)
    squeezed = np.squeeze(array)
    if squeezed.ndim != 2:
        LOGGER.warning("Unsupported YOLO output shape: %s. Need postprocess adapter for this model output.", array.shape)
        return None
    if squeezed.shape[0] <= 256 and squeezed.shape[1] > squeezed.shape[0]:
        squeezed = squeezed.T
    if squeezed.shape[1] < 6:
        LOGGER.warning("Unsupported YOLO output shape after normalization: %s", squeezed.shape)
        return None
    return squeezed.astype(np.float32, copy=False)


def postprocess_yolov8(
    raw: np.ndarray,
    meta: LetterboxMeta,
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.45,
    allowed_classes: set[str] | None = None,
) -> list[YoloDetection]:
    rows = normalize_yolo_output(raw)
    if rows is None:
        return []

    candidates: list[YoloDetection] = []
    for row in rows:
        parsed = parse_yolo_row(row, meta, conf_threshold)
        if parsed is not None and (not allowed_classes or parsed.class_name in allowed_classes):
            candidates.append(parsed)
    return non_max_suppression(candidates, iou_threshold)


def parse_yolo_row(row: np.ndarray, meta: LetterboxMeta, conf_threshold: float) -> YoloDetection | None:
    row_len = int(row.shape[0])
    if row_len == 6:
        x1, y1, x2, y2, confidence, class_id_float = row[:6]
        class_id = int(class_id_float)
        if float(confidence) < conf_threshold:
            return None
        return make_detection_from_xyxy(float(x1), float(y1), float(x2), float(y2), class_id, float(confidence), meta)

    if row_len >= 4 + len(COCO_CLASSES):
        x, y, w, h = [float(v) for v in row[:4]]
        if row_len >= 5 + len(COCO_CLASSES):
            objectness = float(row[4])
            class_scores = row[5 : 5 + len(COCO_CLASSES)]
            class_id = int(np.argmax(class_scores))
            confidence = objectness * float(class_scores[class_id])
        else:
            class_scores = row[4 : 4 + len(COCO_CLASSES)]
            class_id = int(np.argmax(class_scores))
            confidence = float(class_scores[class_id])
        if confidence < conf_threshold:
            return None
        if max(abs(x), abs(y), abs(w), abs(h)) <= 2.0:
            x *= meta.input_width
            w *= meta.input_width
            y *= meta.input_height
            h *= meta.input_height
        return make_detection_from_xywh(x, y, w, h, class_id, confidence, meta)

    LOGGER.debug("Skipping unsupported YOLO row length: %d", row_len)
    return None


def make_detection_from_xywh(x: float, y: float, w: float, h: float, class_id: int, confidence: float, meta: LetterboxMeta) -> YoloDetection | None:
    return make_detection_from_xyxy(x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0, class_id, confidence, meta)


def make_detection_from_xyxy(x1: float, y1: float, x2: float, y2: float, class_id: int, confidence: float, meta: LetterboxMeta) -> YoloDetection | None:
    if max(abs(x1), abs(y1), abs(x2), abs(y2)) <= 2.0:
        x1 *= meta.input_width
        x2 *= meta.input_width
        y1 *= meta.input_height
        y2 *= meta.input_height

    x1 = (x1 - meta.pad_x) / max(meta.ratio, 1e-6)
    x2 = (x2 - meta.pad_x) / max(meta.ratio, 1e-6)
    y1 = (y1 - meta.pad_y) / max(meta.ratio, 1e-6)
    y2 = (y2 - meta.pad_y) / max(meta.ratio, 1e-6)

    x1 = float(np.clip(x1, 0, meta.orig_width - 1))
    x2 = float(np.clip(x2, 0, meta.orig_width - 1))
    y1 = float(np.clip(y1, 0, meta.orig_height - 1))
    y2 = float(np.clip(y2, 0, meta.orig_height - 1))
    if x2 <= x1 or y2 <= y1:
        return None
    class_name = COCO_CLASSES[class_id] if 0 <= class_id < len(COCO_CLASSES) else str(class_id)
    return YoloDetection(class_id, class_name, float(confidence), x1, y1, x2, y2)


def non_max_suppression(detections: list[YoloDetection], iou_threshold: float = 0.45) -> list[YoloDetection]:
    if not detections:
        return []
    kept: list[YoloDetection] = []
    for class_id in sorted({det.class_id for det in detections}):
        class_dets = [det for det in detections if det.class_id == class_id]
        class_dets.sort(key=lambda det: det.confidence, reverse=True)
        while class_dets:
            best = class_dets.pop(0)
            kept.append(best)
            class_dets = [det for det in class_dets if bbox_iou(best, det) < iou_threshold]
    kept.sort(key=lambda det: det.confidence, reverse=True)
    return kept


def bbox_iou(a: YoloDetection, b: YoloDetection) -> float:
    inter_x1 = max(a.x1, b.x1)
    inter_y1 = max(a.y1, b.y1)
    inter_x2 = min(a.x2, b.x2)
    inter_y2 = min(a.y2, b.y2)
    inter_w = max(0.0, inter_x2 - inter_x1)
    inter_h = max(0.0, inter_y2 - inter_y1)
    inter_area = inter_w * inter_h
    area_a = max(0.0, a.x2 - a.x1) * max(0.0, a.y2 - a.y1)
    area_b = max(0.0, b.x2 - b.x1) * max(0.0, b.y2 - b.y1)
    union = area_a + area_b - inter_area
    if union <= 0:
        return 0.0
    return inter_area / union


def draw_detections(frame: np.ndarray, detections: list[YoloDetection]) -> np.ndarray:
    cv2 = import_cv2()
    for det in detections:
        color = color_for_class(det.class_id)
        p1 = (int(round(det.x1)), int(round(det.y1)))
        p2 = (int(round(det.x2)), int(round(det.y2)))
        cv2.rectangle(frame, p1, p2, color, 2)
        label = f"{det.class_name} {det.confidence:.2f}"
        baseline = 0
        (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
        y_text = max(th + baseline + 4, p1[1])
        cv2.rectangle(frame, (p1[0], y_text - th - baseline - 4), (p1[0] + tw + 6, y_text + baseline), color, -1)
        cv2.putText(frame, label, (p1[0] + 3, y_text - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 2, cv2.LINE_AA)
    return frame


def color_for_class(class_id: int) -> tuple[int, int, int]:
    palette = [
        (70, 220, 70),
        (60, 180, 255),
        (255, 190, 60),
        (255, 80, 80),
        (200, 120, 255),
        (80, 220, 220),
    ]
    return palette[class_id % len(palette)]



@contextmanager
def suppress_native_stderr():
    devnull_fd = None
    saved_fd = None
    try:
        saved_fd = os.dup(2)
        devnull_fd = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull_fd, 2)
        yield
    finally:
        if saved_fd is not None:
            os.dup2(saved_fd, 2)
            os.close(saved_fd)
        if devnull_fd is not None:
            os.close(devnull_fd)

def import_cv2() -> Any:
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("opencv-python is required. Run: python -m pip install -r requirements.txt") from exc
    return cv2


if __name__ == "__main__":
    raise SystemExit(main())
