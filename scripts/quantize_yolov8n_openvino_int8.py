#!/usr/bin/env python3
"""Run NNCF INT8 PTQ for the current COCO baseline YOLO OpenVINO IR model."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import traceback
from pathlib import Path
from typing import Any, Iterable

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Quantize current COCO baseline YOLOv8n OpenVINO IR to INT8 with NNCF PTQ.")
    parser.add_argument("--model", default="models/yolov8n_openvino_model/yolov8n.xml")
    parser.add_argument("--calibration-dir", default="dataset/calibration_v4")
    parser.add_argument("--output", default="models/yolov8n_openvino_int8_rc2")
    parser.add_argument("--subset-size", type=int, default=300)
    parser.add_argument("--image-size", type=int, default=640)
    parser.add_argument("--preset", choices=("performance", "mixed"), default="performance")
    parser.add_argument("--target-device", choices=("CPU", "GPU", "NPU", "ANY"), default="NPU")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--output-json", default="reports/rc2_int8_quantization_report.json")
    parser.add_argument("--output-md", default="reports/rc2_int8_quantization_report.md")
    args = parser.parse_args()

    model_path = _root(args.model)
    calibration_dir = _root(args.calibration_dir)
    output_dir = _root(args.output)
    output_xml = output_dir / "yolov8n_int8.xml"
    images = _collect_images(calibration_dir)
    payload: dict[str, Any] = {
        "source_model": str(model_path),
        "output_model": str(output_xml),
        "calibration_dir": str(calibration_dir),
        "calibration_image_count": len(images),
        "subset_size": min(args.subset_size, len(images)),
        "target_device": args.target_device,
        "preset": args.preset,
        "image_size": args.image_size,
        "current_model_type": "COCO BASELINE TEACHER",
        "custom_model_trained": "NO",
        "manual_ground_truth": "NO",
        "status": "PENDING",
        "warnings": [],
    }

    if len(images) < 50:
        payload["warnings"].append("Calibration image count is below 50; continuing because smoke calibration is allowed.")
    if not model_path.exists():
        return _finish(args, payload, "MODEL_NOT_FOUND", f"Model not found: {model_path}", 1)
    if not calibration_dir.exists():
        return _finish(args, payload, "CALIBRATION_DIR_NOT_FOUND", f"Calibration dir not found: {calibration_dir}", 1)
    if not images:
        return _finish(args, payload, "NO_CALIBRATION_IMAGES", "No jpg/png calibration images found.", 1)
    if output_xml.exists() and not args.overwrite and not args.dry_run:
        return _finish(args, payload, "OUTPUT_EXISTS", f"Output exists; pass --overwrite: {output_xml}", 1)

    try:
        import cv2
        import openvino as ov
        _patch_openvino_top_level(ov)
        import nncf
        try:
            from openvino import Core
        except Exception:
            from openvino.runtime import Core
    except Exception as exc:
        return _finish(args, payload, "IMPORT_FAILED", str(exc), 1)

    payload["nncf_version"] = getattr(nncf, "__version__", "unknown")
    payload["openvino_version"] = getattr(ov, "__version__", "unknown")

    if args.dry_run:
        return _finish(args, payload, "DRY_RUN", "Dry run completed; no INT8 model written.", 0)

    try:
        if output_dir.exists() and args.overwrite:
            for name in ("yolov8n_int8.xml", "yolov8n_int8.bin", "metadata.yaml", "quantization_info.json"):
                candidate = output_dir / name
                if candidate.exists():
                    candidate.unlink()
        output_dir.mkdir(parents=True, exist_ok=True)
        core = Core()
        model = core.read_model(str(model_path))
        subset = images[: max(1, min(args.subset_size, len(images)))]
        dataset = nncf.Dataset(subset, lambda path: _preprocess_image(Path(path), args.image_size, cv2))
        quantized = _quantize(nncf, model, dataset, args)
        _save_model(ov, quantized, output_xml)
        _write_metadata(model_path, output_dir, payload)
        if not output_xml.exists():
            return _finish(args, payload, "SAVE_FAILED", f"INT8 XML not written: {output_xml}", 1)
        return _finish(args, payload, "SUCCESS", "NNCF INT8 PTQ completed for COCO baseline teacher.", 0)
    except Exception as exc:
        payload["traceback"] = traceback.format_exc()
        return _finish(args, payload, "QUANTIZATION_FAILED", str(exc), 1)


def _root(path_text: str) -> Path:
    path = Path(path_text)
    return path if path.is_absolute() else ROOT / path


def _collect_images(path: Path) -> list[Path]:
    if not path.exists():
        return []
    suffixes = {".jpg", ".jpeg", ".png", ".bmp"}
    return sorted(item for item in path.rglob("*") if item.is_file() and item.suffix.lower() in suffixes)


def _preprocess_image(path: Path, image_size: int, cv2: Any) -> np.ndarray:
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError(f"Unable to read calibration image: {path}")
    height, width = image.shape[:2]
    ratio = min(image_size / max(1, width), image_size / max(1, height))
    new_width = max(1, int(round(width * ratio)))
    new_height = max(1, int(round(height * ratio)))
    resized = cv2.resize(image, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
    canvas = np.full((image_size, image_size, 3), 114, dtype=np.uint8)
    pad_x = (image_size - new_width) // 2
    pad_y = (image_size - new_height) // 2
    canvas[pad_y:pad_y + new_height, pad_x:pad_x + new_width] = resized
    rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
    return rgb.transpose(2, 0, 1)[None].astype(np.float32) / 255.0


def _quantize(nncf: Any, model: Any, dataset: Any, args: argparse.Namespace) -> Any:
    kwargs: dict[str, Any] = {"subset_size": max(1, int(args.subset_size))}
    preset_enum = getattr(nncf, "QuantizationPreset", None)
    if preset_enum is not None:
        kwargs["preset"] = getattr(preset_enum, args.preset.upper(), args.preset)
    target_enum = getattr(nncf, "TargetDevice", None)
    if target_enum is not None and hasattr(target_enum, args.target_device):
        kwargs["target_device"] = getattr(target_enum, args.target_device)
    try:
        return nncf.quantize(model, dataset, **kwargs)
    except TypeError:
        kwargs.pop("target_device", None)
        try:
            return nncf.quantize(model, dataset, **kwargs)
        except TypeError:
            kwargs.pop("preset", None)
            return nncf.quantize(model, dataset, **kwargs)


def _patch_openvino_top_level(ov: Any) -> None:
    """Expose runtime symbols expected by some NNCF releases."""
    try:
        import openvino.runtime as ovrt
    except Exception:
        return
    for name in dir(ovrt):
        if name.startswith("_"):
            continue
        if not hasattr(ov, name):
            try:
                setattr(ov, name, getattr(ovrt, name))
            except Exception:
                pass
    for module_name in ("op", "opset1", "opset2", "opset3", "opset4", "opset5", "opset6", "opset7", "opset8", "opset9", "opset10", "opset11", "opset12", "opset13"):
        if hasattr(ovrt, module_name):
            module = getattr(ovrt, module_name)
            setattr(ov, module_name, module)
            sys.modules.setdefault(f"openvino.{module_name}", module)
    try:
        import types
        import openvino.runtime.utils.node_factory as node_factory
        utils_pkg = types.ModuleType("openvino.utils")
        utils_pkg.__path__ = []  # type: ignore[attr-defined]
        utils_pkg.node_factory = node_factory
        setattr(ov, "utils", utils_pkg)
        sys.modules["openvino.utils"] = utils_pkg
        sys.modules["openvino.utils.node_factory"] = node_factory
    except Exception:
        pass


def _save_model(ov: Any, model: Any, output_xml: Path) -> None:
    try:
        ov.save_model(model, str(output_xml), compress_to_fp16=False)
    except TypeError:
        ov.save_model(model, str(output_xml))


def _write_metadata(source_model: Path, output_dir: Path, payload: dict[str, Any]) -> None:
    source_meta = source_model.parent / "metadata.yaml"
    if source_meta.exists():
        shutil.copy2(source_meta, output_dir / "metadata.yaml")
    else:
        (output_dir / "metadata.yaml").write_text("model_stage: COCO BASELINE TEACHER\nprecision: INT8\n", encoding="utf-8")
    info_path = output_dir / "quantization_info.json"
    info_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _finish(args: argparse.Namespace, payload: dict[str, Any], status: str, message: str, rc: int) -> int:
    payload["status"] = status
    payload["message"] = message
    json_path = _root(args.output_json)
    md_path = _root(args.output_md)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path.write_text(_markdown(payload), encoding="utf-8")
    print(f"INT8_QUANTIZATION={status}")
    print(f"INT8_MODEL={payload.get('output_model')}")
    print(f"CALIBRATION_IMAGES={payload.get('calibration_image_count')}")
    print(f"REPORT_JSON={json_path}")
    print(f"REPORT_MD={md_path}")
    if message:
        print(message)
    return rc


def _markdown(payload: dict[str, Any]) -> str:
    warnings = payload.get("warnings") or []
    lines = [
        "# RC2 INT8 Quantization Report",
        "",
        f"Status: **{payload.get('status')}**",
        "",
        f"Source model: `{payload.get('source_model')}`",
        "",
        f"Output model: `{payload.get('output_model')}`",
        "",
        f"Calibration images: {payload.get('calibration_image_count')}",
        "",
        f"Subset size: {payload.get('subset_size')}",
        "",
        f"Target device: {payload.get('target_device')}",
        "",
        f"NNCF version: `{payload.get('nncf_version', 'n/a')}`",
        "",
        f"OpenVINO version: `{payload.get('openvino_version', 'n/a')}`",
        "",
        "Current model type: **COCO BASELINE TEACHER**",
        "",
        "Custom model trained: **NO**",
        "",
        "Manual ground truth: **NO**",
        "",
        f"Message: {payload.get('message', '')}",
    ]
    if warnings:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {item}" for item in warnings)
    if payload.get("traceback"):
        lines.extend(["", "## Error Traceback", "", "```text", str(payload["traceback"]), "```"])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())

