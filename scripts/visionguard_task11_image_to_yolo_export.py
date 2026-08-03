#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


DEFAULT_INPUT_DIR = Path("/home/su/桌面/test")
DEFAULT_OUTPUT_DIR = Path("/home/su/桌面/result")
DEFAULT_MODEL = ROOT / "models/yolov8n_openvino_model/yolov8n.xml"
IMAGE_EXTS = {".jpg", ".jpeg", ".png"}
EXPORT_CLASSES = ["person", "bicycle", "car", "motorcycle", "bus", "truck"]
EXPORT_CLASS_IDS = {name: idx for idx, name in enumerate(EXPORT_CLASSES)}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="VisionGuard Task 11 offline image detection and YOLO pseudo-label export."
    )
    parser.add_argument("--input-dir", default=str(DEFAULT_INPUT_DIR), help="Directory containing .jpg/.jpeg/.png images.")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="Directory for annotated images and YOLO labels.")
    parser.add_argument("--yolo-device", default="NPU", help="Requested OpenVINO device. Defaults to NPU.")
    parser.add_argument("--threshold", type=float, default=0.20, help="Detection confidence threshold.")
    parser.add_argument("--model", default=str(DEFAULT_MODEL), help="OpenVINO YOLO XML model path.")
    return parser.parse_args()


def fail(reason: str, **extra: Any) -> int:
    print(f"TASK11_IMAGE_EXPORT_FAIL reason={reason}")
    for key, value in extra.items():
        print(f"{key}={value}")
    return 1


def resolve_path(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = ROOT / path
    return path.resolve()


def collect_images(input_dir: Path) -> list[Path]:
    if not input_dir.exists() or not input_dir.is_dir():
        return []
    return sorted(path for path in input_dir.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTS)


def load_cv2():
    try:
        import cv2  # type: ignore

        return cv2
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(f"OpenCV import failed: {exc}") from exc


def openvino_available_devices() -> list[str]:
    try:
        from openvino import Core  # type: ignore

        return list(getattr(Core(), "available_devices", []))
    except Exception:
        return []


def build_yolo(model: Path, requested_device: str, threshold: float):
    from visionguard.yolo.openvino_yolo import OpenVINOYOLO

    attempts: list[str] = []
    for device in (requested_device, "AUTO", "CPU"):
        normalized = str(device).strip()
        if normalized and normalized not in attempts:
            attempts.append(normalized)

    errors: list[str] = []
    available = openvino_available_devices()
    for device in attempts:
        config = {
            "mode": "real",
            "model": str(model),
            "device": device,
            "confidence_threshold": threshold,
            "iou": 0.45,
            "input_size": 640,
        }
        detector = OpenVINOYOLO(config)
        try:
            detector.load()
            actual = getattr(detector, "device", device)
            return detector, str(actual), available, errors
        except Exception as exc:
            errors.append(f"{device}: {exc}")
    raise RuntimeError("; ".join(errors) if errors else "OpenVINO YOLO load failed")


def clamp_bbox(det: Any, width: int, height: int) -> tuple[float, float, float, float]:
    x1 = max(0.0, min(float(width - 1), float(det.x1)))
    y1 = max(0.0, min(float(height - 1), float(det.y1)))
    x2 = max(0.0, min(float(width - 1), float(det.x2)))
    y2 = max(0.0, min(float(height - 1), float(det.y2)))
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    return x1, y1, x2, y2


def normalized_bbox(x1: float, y1: float, x2: float, y2: float, width: int, height: int) -> tuple[float, float, float, float]:
    box_w = max(0.0, x2 - x1)
    box_h = max(0.0, y2 - y1)
    x_center = x1 + box_w / 2.0
    y_center = y1 + box_h / 2.0
    return (
        max(0.0, min(1.0, x_center / max(1, width))),
        max(0.0, min(1.0, y_center / max(1, height))),
        max(0.0, min(1.0, box_w / max(1, width))),
        max(0.0, min(1.0, box_h / max(1, height))),
    )


def draw_detections(cv2: Any, image: Any, detections: list[Any]) -> Any:
    annotated = image.copy()
    height, width = annotated.shape[:2]
    for det in detections:
        x1, y1, x2, y2 = clamp_bbox(det, width, height)
        if x2 <= x1 or y2 <= y1:
            continue
        color = (54, 211, 153) if det.class_name == "person" else (56, 189, 248)
        cv2.rectangle(annotated, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)
        label = f"{det.class_name} {float(det.confidence):.2f}"
        (text_w, text_h), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.58, 2)
        label_x = int(max(0, min(width - text_w - 4, x1)))
        label_y = int(max(text_h + 6, y1 - 6))
        cv2.rectangle(
            annotated,
            (label_x, label_y - text_h - baseline - 4),
            (label_x + text_w + 6, label_y + baseline),
            color,
            -1,
        )
        cv2.putText(
            annotated,
            label,
            (label_x + 3, label_y - 3),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.58,
            (0, 0, 0),
            2,
            cv2.LINE_AA,
        )
    return annotated


def write_dataset_yaml(path: Path) -> None:
    lines = [
        f"path: {path.parent.as_posix()}",
        "train: images",
        "val: images",
        "names:",
    ]
    lines.extend(f"  {idx}: {name}" for idx, name in enumerate(EXPORT_CLASSES))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_readme(path: Path, input_dir: Path, output_dir: Path, model: Path, requested_device: str, actual_device: str, images_count: int, detections_count: int, labels_count: int) -> None:
    path.write_text(
        "\n".join(
            [
                "# VisionGuard Task 11 离线样例图片检测与 YOLO 伪标注导出",
                "",
                "这是本地样例图片离线检测与伪标注导出演示。",
                f"- 输入目录：`{input_dir}`",
                f"- 输出目录：`{output_dir}`",
                f"- 模型：`{model}`",
                f"- 请求设备：`{requested_device}`",
                f"- 实际使用设备：`{actual_device}`",
                f"- 图片数量：`{images_count}`",
                f"- 检测数量：`{detections_count}`",
                f"- YOLO 标签行数：`{labels_count}`",
                "",
                "输出说明：",
                "- `annotated/` 保存带检测框的图片。",
                "- `images/` 保存复制后的原始图片。",
                "- `labels/` 保存 YOLO 格式伪标注文本。",
                "- `detections.csv` 和 `detections.json` 保存检测结果表格。",
                "- `dataset.yaml` 可作为后续 YOLO 数据集配置入口。",
                "",
                "真实性边界：",
                "- 本流程不是实时摄像头采集结果。",
                "- 伪标注不是人工真值。",
                "- YOLO 导出不等于模型训练完成。",
                "- 本流程不声明 mAP、precision、recall 已完成正式评估。",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def write_truthfulness_note(path: Path) -> None:
    path.write_text(
        "\n".join(
            [
                "# VisionGuard Task 11 真实性边界",
                "",
                "offline_image_demo=true",
                "labels_are_pseudo=true",
                "manual_ground_truth=false",
                "mAP_verified=false",
                "not_live_camera_capture=true",
                "",
                "说明：本任务仅用于本地样例图片离线检测与 YOLO 伪标注导出，不代表实时道路主摄证据，也不代表专用模型训练或正式精度评估已完成。",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    args = parse_args()
    input_dir = resolve_path(args.input_dir)
    output_dir = resolve_path(args.output_dir)
    model = resolve_path(args.model)
    requested_device = str(args.yolo_device)

    images = collect_images(input_dir)
    if not images:
        return fail("NO_IMAGES_FOUND", input_dir=input_dir)
    if not model.exists():
        return fail("MODEL_NOT_FOUND", model=model)

    try:
        cv2 = load_cv2()
        detector, actual_device, available_devices, load_errors = build_yolo(model, requested_device, float(args.threshold))
    except Exception as exc:
        return fail("YOLO_OPENVINO_LOAD_FAILED", error=exc)

    annotated_dir = output_dir / "annotated"
    labels_dir = output_dir / "labels"
    images_dir = output_dir / "images"
    annotated_dir.mkdir(parents=True, exist_ok=True)
    labels_dir.mkdir(parents=True, exist_ok=True)
    images_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    detections_json: list[dict[str, Any]] = []
    labels_count = 0

    for image_path in images:
        frame = cv2.imread(str(image_path))
        if frame is None:
            rows.append(
                {
                    "image": image_path.name,
                    "class_id": "",
                    "class_name": "IMAGE_READ_FAILED",
                    "confidence": "",
                    "x1": "",
                    "y1": "",
                    "x2": "",
                    "y2": "",
                    "x_center_norm": "",
                    "y_center_norm": "",
                    "width_norm": "",
                    "height_norm": "",
                    "export_class_id": "",
                }
            )
            (labels_dir / f"{image_path.stem}.txt").write_text("", encoding="utf-8")
            continue

        height, width = frame.shape[:2]
        detections = detector.infer(frame)
        annotated = draw_detections(cv2, frame, detections)
        cv2.imwrite(str(annotated_dir / image_path.name), annotated)
        shutil.copy2(image_path, images_dir / image_path.name)

        label_lines: list[str] = []
        for det in detections:
            x1, y1, x2, y2 = clamp_bbox(det, width, height)
            x_center, y_center, box_w, box_h = normalized_bbox(x1, y1, x2, y2, width, height)
            export_class_id = EXPORT_CLASS_IDS.get(str(det.class_name))
            row = {
                "image": image_path.name,
                "class_id": int(det.class_id),
                "class_name": str(det.class_name),
                "confidence": round(float(det.confidence), 6),
                "x1": round(x1, 3),
                "y1": round(y1, 3),
                "x2": round(x2, 3),
                "y2": round(y2, 3),
                "x_center_norm": round(x_center, 8),
                "y_center_norm": round(y_center, 8),
                "width_norm": round(box_w, 8),
                "height_norm": round(box_h, 8),
                "export_class_id": "" if export_class_id is None else export_class_id,
            }
            rows.append(row)
            detections_json.append(row.copy())
            if export_class_id is not None and box_w > 0.0 and box_h > 0.0:
                label_lines.append(f"{export_class_id} {x_center:.8f} {y_center:.8f} {box_w:.8f} {box_h:.8f}")

        labels_count += len(label_lines)
        (labels_dir / f"{image_path.stem}.txt").write_text("\n".join(label_lines) + ("\n" if label_lines else ""), encoding="utf-8")

    csv_path = output_dir / "detections.csv"
    csv_fields = [
        "image",
        "class_id",
        "class_name",
        "confidence",
        "x1",
        "y1",
        "x2",
        "y2",
        "x_center_norm",
        "y_center_norm",
        "width_norm",
        "height_norm",
        "export_class_id",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=csv_fields)
        writer.writeheader()
        writer.writerows(rows)

    json_path = output_dir / "detections.json"
    payload = {
        "input_dir": str(input_dir),
        "output_dir": str(output_dir),
        "model": str(model),
        "requested_device": requested_device,
        "actual_device": actual_device,
        "available_devices": available_devices,
        "device_fallback_errors": load_errors,
        "threshold": float(args.threshold),
        "images_count": len(images),
        "detections_count": len(detections_json),
        "labels_count": labels_count,
        "labels_are_pseudo": True,
        "manual_ground_truth": False,
        "mAP_verified": False,
        "export_classes": EXPORT_CLASSES,
        "detections": detections_json,
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    dataset_yaml = output_dir / "dataset.yaml"
    write_dataset_yaml(dataset_yaml)
    write_readme(
        output_dir / "README.md",
        input_dir,
        output_dir,
        model,
        requested_device,
        actual_device,
        len(images),
        len(detections_json),
        labels_count,
    )
    write_truthfulness_note(output_dir / "truthfulness_note.md")

    print("TASK11_IMAGE_EXPORT_PASS")
    print(f"input_dir={input_dir}")
    print(f"output_dir={output_dir}")
    print(f"model={model}")
    print(f"requested_device={requested_device}")
    print(f"actual_device={actual_device}")
    print(f"images_count={len(images)}")
    print(f"detections_count={len(detections_json)}")
    print(f"labels_count={labels_count}")
    print(f"annotated_dir={annotated_dir}")
    print(f"labels_dir={labels_dir}")
    print(f"dataset_yaml={dataset_yaml}")
    print("labels_are_pseudo=True")
    print("manual_ground_truth=False")
    print("mAP_verified=False")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
