#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import platform
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = ROOT / "models"
REQUIREMENTS_OPENVINO = ROOT / "requirements-openvino.txt"
MODEL_SUFFIXES = {".xml", ".bin", ".onnx", ".pt"}


class Reporter:
    def __init__(self) -> None:
        self.pass_count = 0
        self.warn_count = 0
        self.fail_count = 0

    def pass_(self, msg: str) -> None:
        self.pass_count += 1
        print(f"PASS {msg}")

    def warn(self, msg: str) -> None:
        self.warn_count += 1
        print(f"WARN {msg}")

    def fail(self, msg: str) -> None:
        self.fail_count += 1
        print(f"FAIL {msg}")


def main() -> int:
    reporter = Reporter()
    print("VisionGuard OpenVINO / YOLO environment check")
    print(f"Project root: {ROOT}")

    _check_venv(reporter)
    _check_python(reporter)
    openvino_info = _check_openvino(reporter)
    model_files = _check_models(reporter)
    _check_requirements_openvino(reporter)
    _print_summary_and_next_steps(reporter, openvino_info, model_files)
    return 0


def _check_venv(reporter: Reporter) -> None:
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    if in_venv:
        reporter.pass_(f"Running inside venv: {sys.prefix}")
    else:
        reporter.warn("Not running inside venv")


def _check_python(reporter: Reporter) -> None:
    version = platform.python_version()
    reporter.pass_(f"Python version: {version}")


def _check_openvino(reporter: Reporter) -> dict[str, Any]:
    info: dict[str, Any] = {"installed": False, "core": None, "devices": []}
    if importlib.util.find_spec("openvino") is None:
        reporter.warn("OpenVINO is not installed")
        return info

    try:
        import openvino as ov
    except Exception as exc:
        reporter.fail(f"OpenVINO import failed: {exc}")
        return info

    version = getattr(ov, "__version__", "unknown")
    reporter.pass_(f"OpenVINO installed: version={version}")
    info["installed"] = True

    Core = None
    try:
        from openvino import Core as OpenVINOCore
        Core = OpenVINOCore
        reporter.pass_("OpenVINO Core import path: from openvino import Core")
    except Exception:
        try:
            from openvino.runtime import Core as OpenVINOCore
            Core = OpenVINOCore
            reporter.pass_("OpenVINO Core import path: from openvino.runtime import Core")
        except Exception as exc:
            reporter.fail(f"OpenVINO Core import failed: {exc}")
            return info

    try:
        core = Core()
        info["core"] = core
        devices = list(getattr(core, "available_devices", []))
        info["devices"] = devices
        if devices:
            reporter.pass_("OpenVINO available devices:")
            for device in devices:
                print(f"  - {device}")
        else:
            reporter.warn("OpenVINO Core created but no available devices reported")
        print("INFO AUTO is a later inference configuration option, not an available_devices entry requirement")
    except Exception as exc:
        reporter.fail(f"OpenVINO Core creation failed: {exc}")
    return info


def _check_models(reporter: Reporter) -> list[Path]:
    if not MODELS_DIR.exists():
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        reporter.warn(f"models/ directory did not exist; created: {MODELS_DIR}")
    else:
        reporter.pass_(f"models/ directory exists: {MODELS_DIR}")

    model_files = sorted(path for path in MODELS_DIR.rglob("*") if path.is_file() and path.suffix.lower() in MODEL_SUFFIXES)
    if model_files:
        reporter.pass_("Model files found:")
        for path in model_files:
            print(f"  - {path.relative_to(ROOT)}")
    else:
        reporter.warn("No model files found in models/ (.xml, .bin, .onnx, .pt)")
    return model_files


def _check_requirements_openvino(reporter: Reporter) -> None:
    if REQUIREMENTS_OPENVINO.exists():
        reporter.pass_(f"requirements-openvino.txt exists: {REQUIREMENTS_OPENVINO}")
        text = REQUIREMENTS_OPENVINO.read_text(encoding="utf-8")
        missing = [item for item in ("openvino", "openvino-dev") if item not in text]
        if missing:
            reporter.warn(f"requirements-openvino.txt missing entries: {', '.join(missing)}")
        return
    REQUIREMENTS_OPENVINO.write_text("openvino\nopenvino-dev\n", encoding="utf-8")
    reporter.warn(f"requirements-openvino.txt did not exist; created: {REQUIREMENTS_OPENVINO}")


def _print_summary_and_next_steps(reporter: Reporter, openvino_info: dict[str, Any], model_files: list[Path]) -> None:
    print("")
    print(f"Summary: PASS={reporter.pass_count} WARN={reporter.warn_count} FAIL={reporter.fail_count}")
    print("Next steps:")
    if not openvino_info.get("installed"):
        print("- OpenVINO is not installed. Run: python -m pip install -r requirements-openvino.txt")
    elif not model_files:
        print("- OpenVINO is installed but no model was found. Put a YOLO model into models/.")
    else:
        print("- OpenVINO and model files are present. Next: run a single front_main inference test.")
    print("- Keep configs/hardware.yaml yolo.mode as mock until real inference is independently validated.")


if __name__ == "__main__":
    raise SystemExit(main())
