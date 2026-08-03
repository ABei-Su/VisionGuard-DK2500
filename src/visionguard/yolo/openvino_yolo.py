from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import logging
import math
import time

import numpy as np

from visionguard.config import coerce_input_size, project_root
from visionguard.types import Detection


LOGGER = logging.getLogger(__name__)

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


class OpenVINOYOLO:
    def __init__(self, config: dict[str, Any], mock: bool | None = None) -> None:
        self.config = config
        self.mode = str(config.get("mode", "mock" if mock else "real")).lower()
        self.mock = bool(mock if mock is not None else self.mode == "mock")
        self.mock_classes = [str(v) for v in config.get("mock_classes", ["person", "bicycle", "motorcycle", "car"])]
        self.allowed_classes = _parse_allowed_classes(config.get("allowed_classes"))
        self.classes = COCO_CLASSES
        model_text = str(config.get("model") or config.get("model_path") or "")
        self.model_path = _resolve_model_path(model_text) if model_text else None
        self.device = str(config.get("device", "CPU"))
        self.input_width, self.input_height = coerce_input_size(config.get("input_size", 640))
        self.conf_threshold = float(config.get("conf", config.get("conf_threshold", config.get("confidence_threshold", 0.25))))
        self.iou_threshold = float(config.get("iou", config.get("iou_threshold", 0.45)))
        self.camera = str(config.get("camera", "front_main"))
        self.compiled_model: Any | None = None
        self.input_layer: Any | None = None
        self.output_layer: Any | None = None
        self.input_shape: str = "unknown"
        self.output_shape: str = "unknown"
        self.version: str = "unknown"
        self.available_devices: list[str] = []
        self.start_s = time.time()
        self.last_inference_ms: float | None = None
        self.last_total_ms: float | None = None
        self.last_fps: float | None = None
        self.last_raw_rows_count: int = 0
        self.last_candidate_count: int = 0
        self.last_filtered_count: int = 0
        self.last_preprocess: dict[str, Any] = {}

    @property
    def available(self) -> bool:
        try:
            import openvino as ov  # noqa: F401
        except ImportError:
            return False
        return True

    def load(self) -> None:
        if self.mock:
            LOGGER.info("OpenVINO YOLO opened in mock mode")
            return
        if self.model_path is None:
            raise RuntimeError("YOLO real mode requires yolo.model or yolo.model_path in configs/hardware.yaml")
        if not self.model_path.exists():
            raise RuntimeError(f"YOLO model file does not exist: {self.model_path}")

        try:
            _ov, Core, version = _import_openvino_core()
            self.version = version
            core = Core()
            self.available_devices = list(getattr(core, "available_devices", []))
            model = core.read_model(str(self.model_path))
            self.compiled_model = core.compile_model(model, self.device)
            self.input_layer = self.compiled_model.input(0)
            self.output_layer = self.compiled_model.output(0)
            self.input_shape = str(getattr(self.input_layer, "shape", "unknown"))
            self.output_shape = str(getattr(self.output_layer, "shape", "unknown"))
        except Exception as exc:
            raise RuntimeError(f"OpenVINO YOLO load failed: {exc}") from exc

        LOGGER.info("OpenVINO version: %s", self.version)
        LOGGER.info("OpenVINO available_devices: %s", ", ".join(self.available_devices) if self.available_devices else "none")
        LOGGER.info("OpenVINO YOLO device: %s", self.device)
        LOGGER.info("OpenVINO YOLO model path: %s", self.model_path)
        LOGGER.info("OpenVINO YOLO input shape: %s", self.input_shape)
        LOGGER.info("OpenVINO YOLO output shape: %s", self.output_shape)
        LOGGER.info("OpenVINO YOLO allowed_classes: %s", ", ".join(sorted(self.allowed_classes)) if self.allowed_classes else "all")

    def infer(self, frame: np.ndarray) -> list[Detection]:
        if self.mock or self.compiled_model is None:
            self.last_inference_ms = None
            self.last_total_ms = None
            self.last_fps = None
            return self._mock_detections(frame)

        try:
            total_start = time.perf_counter()
            tensor, meta = self._preprocess(frame)
            infer_start = time.perf_counter()
            raw = _infer_raw(self.compiled_model, self.output_layer, tensor)
            self.last_inference_ms = (time.perf_counter() - infer_start) * 1000.0
            detections = self._postprocess(raw, meta)
            self.last_total_ms = (time.perf_counter() - total_start) * 1000.0
            self.last_fps = 1000.0 / self.last_inference_ms if self.last_inference_ms and self.last_inference_ms > 0 else None
            LOGGER.debug(
                "OpenVINO YOLO inference_ms=%.1f approx_fps=%.2f detections=%d",
                self.last_inference_ms,
                self.last_fps or 0.0,
                len(detections),
            )
            return detections
        except Exception as exc:
            LOGGER.warning("OpenVINO YOLO inference failed: %s", exc)
            return []

    def _preprocess(self, frame: np.ndarray) -> tuple[np.ndarray, LetterboxMeta]:
        cv2 = _import_cv2()
        orig_height, orig_width = frame.shape[:2]
        ratio = min(self.input_width / max(1, orig_width), self.input_height / max(1, orig_height))
        new_width = max(1, int(round(orig_width * ratio)))
        new_height = max(1, int(round(orig_height * ratio)))
        resized = cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
        canvas = np.full((self.input_height, self.input_width, 3), 114, dtype=np.uint8)
        pad_x = (self.input_width - new_width) // 2
        pad_y = (self.input_height - new_height) // 2
        canvas[pad_y : pad_y + new_height, pad_x : pad_x + new_width] = resized
        rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
        tensor = rgb.transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        self.last_preprocess = {
            "orig_width": orig_width,
            "orig_height": orig_height,
            "input_width": self.input_width,
            "input_height": self.input_height,
            "ratio": ratio,
            "pad_x": pad_x,
            "pad_y": pad_y,
        }
        return tensor, LetterboxMeta(orig_width, orig_height, self.input_width, self.input_height, ratio, pad_x, pad_y)

    def _postprocess(self, raw: np.ndarray, meta: LetterboxMeta) -> list[Detection]:
        rows = _normalize_yolo_output(raw)
        if rows is None:
            self.last_raw_rows_count = 0
            self.last_candidate_count = 0
            self.last_filtered_count = 0
            return []
        self.last_raw_rows_count = int(rows.shape[0])
        candidates: list[Detection] = []
        for row in rows:
            det = self._parse_row(row, meta)
            if det is not None:
                candidates.append(det)
        self.last_candidate_count = len(candidates)
        kept = _nms(candidates, self.iou_threshold)
        self.last_filtered_count = len(kept)
        return kept

    def _parse_row(self, row: np.ndarray, meta: LetterboxMeta) -> Detection | None:
        row_len = int(row.shape[0])
        if row_len == 6:
            x1, y1, x2, y2, confidence, class_id_float = row[:6]
            confidence = float(confidence)
            if confidence < self.conf_threshold:
                return None
            return self._make_detection_xyxy(float(x1), float(y1), float(x2), float(y2), int(class_id_float), confidence, meta)

        if row_len >= 4 + len(self.classes):
            x, y, w, h = [float(v) for v in row[:4]]
            if row_len >= 5 + len(self.classes):
                objectness = float(row[4])
                class_scores = row[5 : 5 + len(self.classes)]
                class_id = int(np.argmax(class_scores))
                confidence = objectness * float(class_scores[class_id])
            else:
                class_scores = row[4 : 4 + len(self.classes)]
                class_id = int(np.argmax(class_scores))
                confidence = float(class_scores[class_id])
            if confidence < self.conf_threshold:
                return None
            if max(abs(x), abs(y), abs(w), abs(h)) <= 2.0:
                x *= meta.input_width
                w *= meta.input_width
                y *= meta.input_height
                h *= meta.input_height
            return self._make_detection_xywh(x, y, w, h, class_id, confidence, meta)

        LOGGER.debug("Skipping unsupported YOLO row length: %d", row_len)
        return None

    def _make_detection_xywh(self, x: float, y: float, w: float, h: float, class_id: int, confidence: float, meta: LetterboxMeta) -> Detection | None:
        return self._make_detection_xyxy(x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0, class_id, confidence, meta)

    def _make_detection_xyxy(self, x1: float, y1: float, x2: float, y2: float, class_id: int, confidence: float, meta: LetterboxMeta) -> Detection | None:
        if max(abs(x1), abs(y1), abs(x2), abs(y2)) <= 2.0:
            x1 *= meta.input_width
            x2 *= meta.input_width
            y1 *= meta.input_height
            y2 *= meta.input_height

        x1, y1, x2, y2 = scale_bbox_from_model_to_frame((x1, y1, x2, y2), meta)
        if x2 <= x1 or y2 <= y1:
            return None
        class_name = self.classes[class_id] if 0 <= class_id < len(self.classes) else str(class_id)
        if self.allowed_classes and class_name not in self.allowed_classes:
            return None
        return Detection(class_id, class_name, float(confidence), x1, y1, x2, y2, None)

    def _mock_detections(self, frame: np.ndarray) -> list[Detection]:
        height, width = frame.shape[:2]
        t = time.time() - self.start_s
        detections: list[Detection] = []
        scenarios = [name for name in ("person", "bicycle", "motorcycle", "car") if name in self.mock_classes] or self.mock_classes or ["person"]
        class_name = scenarios[int(t // 4) % len(scenarios)]
        class_id = self.mock_classes.index(class_name) if class_name in self.mock_classes else 0
        cx = width * (0.45 + 0.18 * math.sin(t * 0.7))
        cy = height * (0.56 + 0.06 * math.sin(t * 0.4))
        box_w = width * (0.12 + 0.04 * math.sin(t * 0.9) ** 2)
        box_h = height * (0.24 if class_name in {"person", "motorcycle"} else 0.18)
        distance = 1.2 + 5.0 * ((math.sin(t * 0.42) + 1.0) / 2.0)
        detections.append(
            Detection(
                class_id=class_id,
                class_name=class_name,
                confidence=0.68 + 0.2 * abs(math.sin(t)),
                x1=max(0.0, cx - box_w / 2.0),
                y1=max(0.0, cy - box_h / 2.0),
                x2=min(float(width - 1), cx + box_w / 2.0),
                y2=min(float(height - 1), cy + box_h / 2.0),
                distance_m=distance,
            )
        )
        if int(t) % 7 in (0, 1):
            detections.append(Detection(0, "person", 0.74, width * 0.12, height * 0.45, width * 0.22, height * 0.82, 3.2))
        return detections



def scale_bbox_from_model_to_frame(bbox: tuple[float, float, float, float] | list[float], meta: LetterboxMeta) -> tuple[float, float, float, float]:
    """Map YOLO model/letterbox xyxy coordinates back to original frame xyxy."""
    x1, y1, x2, y2 = [float(v) for v in bbox[:4]]
    if max(abs(x1), abs(y1), abs(x2), abs(y2)) <= 2.0:
        x1 *= meta.input_width
        x2 *= meta.input_width
        y1 *= meta.input_height
        y2 *= meta.input_height
    x1 = (x1 - meta.pad_x) / max(meta.ratio, 1e-6)
    x2 = (x2 - meta.pad_x) / max(meta.ratio, 1e-6)
    y1 = (y1 - meta.pad_y) / max(meta.ratio, 1e-6)
    y2 = (y2 - meta.pad_y) / max(meta.ratio, 1e-6)
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    x1 = float(np.clip(x1, 0, meta.orig_width - 1))
    x2 = float(np.clip(x2, 0, meta.orig_width - 1))
    y1 = float(np.clip(y1, 0, meta.orig_height - 1))
    y2 = float(np.clip(y2, 0, meta.orig_height - 1))
    return x1, y1, x2, y2

def _parse_allowed_classes(value: Any) -> set[str]:
    if value is None:
        return set()
    if isinstance(value, str):
        return {item.strip() for item in value.split(",") if item.strip()}
    if isinstance(value, (list, tuple, set)):
        return {str(item).strip() for item in value if str(item).strip()}
    return set()


def _resolve_model_path(path_text: str) -> Path:
    if not path_text:
        return Path("")
    path = Path(path_text)
    if path.is_absolute():
        return path
    return project_root() / path


def _import_openvino_core() -> tuple[Any, Any, str]:
    try:
        import openvino as ov
    except Exception as exc:
        raise RuntimeError("OpenVINO is not installed. Run: python -m pip install -r requirements-openvino.txt") from exc
    version = getattr(ov, "__version__", "unknown")
    try:
        from openvino import Core
    except Exception:
        try:
            from openvino.runtime import Core
        except Exception as exc:
            raise RuntimeError("OpenVINO Core import failed") from exc
    return ov, Core, version


def _infer_raw(compiled_model: Any, output_layer: Any, tensor: np.ndarray) -> np.ndarray:
    outputs = compiled_model([tensor])
    if hasattr(outputs, "__getitem__"):
        try:
            return np.asarray(outputs[output_layer])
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


def _normalize_yolo_output(raw: np.ndarray) -> np.ndarray | None:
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


def _nms(detections: list[Detection], iou_threshold: float) -> list[Detection]:
    if not detections:
        return []
    kept: list[Detection] = []
    for class_id in sorted({det.class_id for det in detections}):
        pending = [det for det in detections if det.class_id == class_id]
        pending.sort(key=lambda det: det.confidence, reverse=True)
        while pending:
            best = pending.pop(0)
            kept.append(best)
            pending = [det for det in pending if _bbox_iou(best, det) < iou_threshold]
    kept.sort(key=lambda det: det.confidence, reverse=True)
    return kept


def _bbox_iou(a: Detection, b: Detection) -> float:
    inter_x1 = max(a.x1, b.x1)
    inter_y1 = max(a.y1, b.y1)
    inter_x2 = min(a.x2, b.x2)
    inter_y2 = min(a.y2, b.y2)
    inter_area = max(0.0, inter_x2 - inter_x1) * max(0.0, inter_y2 - inter_y1)
    area_a = max(0.0, a.x2 - a.x1) * max(0.0, a.y2 - a.y1)
    area_b = max(0.0, b.x2 - b.x1) * max(0.0, b.y2 - b.y1)
    union = area_a + area_b - inter_area
    if union <= 0:
        return 0.0
    return inter_area / union


def _import_cv2() -> Any:
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("opencv-python is required for YOLO preprocessing") from exc
    return cv2
