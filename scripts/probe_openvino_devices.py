#!/usr/bin/env python3
from __future__ import annotations

import argparse
import glob
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe OpenVINO CPU/GPU/NPU/AUTO device readiness for VisionGuard.")
    parser.add_argument("--model", default="models/yolov8n_openvino_model/yolov8n.xml")
    args = parser.parse_args()
    model_path = Path(args.model)
    if not model_path.is_absolute():
        model_path = ROOT / model_path

    print(f"MODEL={model_path}")
    print(f"uname={platform.platform()}")
    _print_command("lsb_release", ["lsb_release", "-a"])
    accel = sorted(glob.glob("/dev/accel*"))
    dri = sorted(glob.glob("/dev/dri/renderD*"))
    print("device_nodes=" + (", ".join(accel + dri) if accel or dri else "none"))
    _print_dmesg_hint()

    try:
        import openvino as ov
        try:
            from openvino import Core
        except Exception:
            from openvino.runtime import Core
    except Exception as exc:
        print(f"OpenVINO_IMPORT_FAILED={exc}")
        return 1

    print(f"openvino_version={getattr(ov, '__version__', 'unknown')}")
    core = Core()
    available = list(getattr(core, "available_devices", []))
    print("available_devices=" + (", ".join(available) if available else "none"))

    model = None
    if model_path.exists():
        try:
            model = core.read_model(str(model_path))
        except Exception as exc:
            print(f"MODEL_READ_FAILED={exc}")
    else:
        print("MODEL_NOT_FOUND")

    results: dict[str, tuple[str, str]] = {}
    for device in ("CPU", "GPU", "NPU", "AUTO"):
        if device != "AUTO" and device not in available:
            results[device] = ("NOT_AVAILABLE", "not listed in Core().available_devices")
            continue
        if model is None:
            results[device] = ("COMPILE_FAILED", "model unavailable")
            continue
        try:
            compiled = core.compile_model(model, device)
            _ = compiled.input(0)
            results[device] = ("AVAILABLE", "compile ok")
        except Exception as exc:
            results[device] = ("COMPILE_FAILED", str(exc).splitlines()[0][:240])

    for device, (status, message) in results.items():
        print(f"{device}: {status} | {message}")

    npu_status = results.get("NPU", ("NOT_AVAILABLE", ""))[0]
    if "NPU" not in available:
        print("NPU_NOT_VISIBLE_TO_OPENVINO")
        print("NPU_NOT_AVAILABLE")
    elif npu_status == "AVAILABLE":
        print("NPU_READY")
    else:
        print("NPU_COMPILE_FAILED")
    return 0


def _print_command(label: str, cmd: list[str]) -> None:
    try:
        proc = subprocess.run(cmd, check=False, text=True, capture_output=True, timeout=3)
    except Exception as exc:
        print(f"{label}=unavailable ({exc})")
        return
    output = (proc.stdout or proc.stderr or "").strip().replace("\n", " | ")
    print(f"{label}={output[:500] if output else 'no output'}")


def _print_dmesg_hint() -> None:
    try:
        proc = subprocess.run(["dmesg"], check=False, text=True, capture_output=True, timeout=3)
        text = (proc.stdout or proc.stderr or "").splitlines()
        matches = [line for line in text if any(term in line.lower() for term in ("npu", "vpu", "intel_vpu"))]
        if matches:
            print("dmesg_npu=" + " | ".join(matches[-8:])[:800])
        else:
            print("dmesg_npu=no visible npu/vpu/intel_vpu lines")
    except Exception as exc:
        print(f"dmesg_npu=unavailable ({exc})")


if __name__ == "__main__":
    raise SystemExit(main())

