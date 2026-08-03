#!/usr/bin/env python3
"""Auto-generate VisionGuard pseudo labels from raw three-camera sessions."""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cv2

from visionguard.perception.pseudo_labeler import TRAINING_CLASSES, PseudoLabeler, load_pseudo_label_rules
from visionguard.yolo.openvino_yolo import OpenVINOYOLO


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate pseudo labels with a COCO teacher model. Pseudo labels are not ground truth.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", default="")
    parser.add_argument("--model", default="models/yolov8n_openvino_model/yolov8n.xml")
    parser.add_argument("--device", choices=("NPU", "CPU", "AUTO"), default="NPU")
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--save-preview", action="store_true")
    parser.add_argument("--max-images", type=int, default=0)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    input_dir = _root(args.input)
    if not input_dir.exists():
        raise FileNotFoundError(f"Input session not found: {input_dir}")
    output_dir = _root(args.output) if args.output else ROOT / "dataset" / "pseudo_v4" / input_dir.name
    if output_dir.exists() and any(output_dir.iterdir()) and not args.overwrite:
        raise FileExistsError(f"Output exists: {output_dir}. Pass --overwrite to reuse it.")
    output_dir.mkdir(parents=True, exist_ok=True)

    model_path = _root(args.model)
    device, fallback = _select_device(args.device)
    engine = _load_yolo(model_path, device, args.conf)
    labeler = PseudoLabeler(load_pseudo_label_rules(ROOT / "configs" / "pseudo_label_rules.yaml"), source_model=f"COCO_BASELINE_TEACHER:{model_path.name}")

    stats = {"images": 0, "accepted": 0, "rejected": 0, "blocked": 0, "device": device, "fallback": fallback, "classes": TRAINING_CLASSES}
    for camera in ("front", "left", "right"):
        image_paths = sorted((input_dir / camera).glob("*.jpg"))
        if args.max_images > 0:
            image_paths = image_paths[: args.max_images]
        for image_path in image_paths:
            frame = cv2.imread(str(image_path))
            if frame is None:
                continue
            h, w = frame.shape[:2]
            detections = engine.infer(frame)
            pseudo = labeler.build_frame(str(image_path), camera, w, h, detections)
            _write_frame_outputs(output_dir, camera, image_path, frame, pseudo, save_preview=args.save_preview)
            stats["images"] += 1
            stats["accepted"] += len(pseudo.labels)
            stats["rejected"] += len(pseudo.rejected)
            stats["blocked"] += sum(1 for label in pseudo.rejected if label.reason == "blocked_class")

    report = {
        "timestamp": time.time(),
        "input": str(input_dir),
        "output": str(output_dir),
        "model": str(model_path),
        "device": device,
        "fallback": fallback,
        "stats": stats,
        "warning": "Pseudo labels are automatically generated and may contain errors.",
    }
    (output_dir / "pseudo_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (output_dir / "pseudo_report.md").write_text(_report_md(report), encoding="utf-8")
    print(f"PSEUDO_OUTPUT={output_dir}")
    print(f"DEVICE={device}")
    print(f"ACCEPTED={stats['accepted']} REJECTED={stats['rejected']} BLOCKED={stats['blocked']}")
    return 0


def _load_yolo(model_path: Path, device: str, conf: float) -> OpenVINOYOLO:
    base = _load_base_console()
    engine = OpenVINOYOLO({"mode": "real", "model": str(model_path), "device": device, "conf": conf, "iou_threshold": 0.45, "input_size": 640, "allowed_classes": []})
    labels, _ = base._load_labels(model_path)
    if labels:
        engine.classes = labels
    try:
        engine.load()
    except Exception:
        if device != "CPU":
            engine = OpenVINOYOLO({"mode": "real", "model": str(model_path), "device": "CPU", "conf": conf, "iou_threshold": 0.45, "input_size": 640, "allowed_classes": []})
            if labels:
                engine.classes = labels
            engine.load()
        else:
            raise
    base._patch_yolo_input_layout(engine)
    return engine


def _write_frame_outputs(output_dir: Path, camera: str, image_path: Path, frame: Any, pseudo: Any, *, save_preview: bool) -> None:
    for sub in ("images", "labels", "pseudo_json"):
        (output_dir / sub / camera).mkdir(parents=True, exist_ok=True)
    shutil.copy2(image_path, output_dir / "images" / camera / image_path.name)
    accepted = pseudo.accepted_labels()
    (output_dir / "labels" / camera / image_path.with_suffix(".txt").name).write_text("\n".join(label.yolo_line() for label in accepted) + ("\n" if accepted else ""), encoding="utf-8")
    payload = {
        "image_path": str(image_path),
        "camera": camera,
        "width": pseudo.width,
        "height": pseudo.height,
        "labels": [label.to_dict() for label in pseudo.labels],
        "rejected": [label.to_dict() for label in pseudo.rejected],
        "warning": "Pseudo labels are automatically generated and may contain errors.",
    }
    (output_dir / "pseudo_json" / camera / image_path.with_suffix(".json").name).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if save_preview:
        (output_dir / "preview" / camera).mkdir(parents=True, exist_ok=True)
        preview = frame.copy()
        for label in accepted:
            x1, y1, x2, y2 = [int(v) for v in label.bbox_xyxy]
            cv2.rectangle(preview, (x1, y1), (x2, y2), (255, 210, 120), 2)
            cv2.putText(preview, f"{label.class_name} {label.confidence:.2f}", (x1, max(16, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 210, 120), 1, cv2.LINE_AA)
        cv2.imwrite(str(output_dir / "preview" / camera / image_path.name), preview)


def _select_device(requested: str) -> tuple[str, bool]:
    if requested == "CPU":
        return "CPU", False
    try:
        try:
            from openvino import Core
        except Exception:
            from openvino.runtime import Core
        available = list(getattr(Core(), "available_devices", []))
    except Exception:
        available = []
    if requested == "NPU" and "NPU" in available:
        return "NPU", False
    if requested == "AUTO" and "NPU" in available:
        return "NPU", False
    return "CPU", requested != "CPU"


def _load_base_console() -> Any:
    path = ROOT / "scripts" / "visionguard_operator_console.py"
    spec = importlib.util.spec_from_file_location("visionguard_operator_console_pseudo", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _report_md(report: dict[str, Any]) -> str:
    stats = report["stats"]
    return (
        "# Pseudo Label Report\n\n"
        "Pseudo labels are automatically generated and may contain errors.\n\n"
        f"- input: `{report['input']}`\n"
        f"- output: `{report['output']}`\n"
        f"- model: `{report['model']}`\n"
        f"- device: `{report['device']}`\n"
        f"- images: `{stats['images']}`\n"
        f"- accepted: `{stats['accepted']}`\n"
        f"- rejected: `{stats['rejected']}`\n"
        f"- blocked: `{stats['blocked']}`\n"
    )


def _root(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


if __name__ == "__main__":
    raise SystemExit(main())

