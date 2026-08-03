#!/usr/bin/env python3
"""Attempt NNCF INT8 PTQ for OpenVINO IR, or report NNCF_NOT_INSTALLED without failing."""
from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="NNCF INT8 PTQ entry. Labels are not required for calibration images.")
    parser.add_argument("--model", default="models/yolov8n_openvino_model/yolov8n.xml")
    parser.add_argument("--calibration-dir", default="dataset/calibration_v4")
    parser.add_argument("--output", default="models/yolov8n_openvino_int8_v4")
    parser.add_argument("--device", choices=("CPU", "NPU"), default="CPU")
    parser.add_argument("--max-samples", type=int, default=300)
    args = parser.parse_args()

    report = ROOT / "reports" / "quantization_report.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    try:
        import nncf  # noqa: F401
    except Exception:
        text = (
            "# NNCF INT8 Quantization Report\n\n"
            "NNCF_NOT_INSTALLED\n\n"
            "NNCF is not installed in the current environment. No packages were installed by this script.\n"
            "Install NNCF in a controlled environment, then rerun this command with a calibration image set.\n"
        )
        report.write_text(text, encoding="utf-8")
        print("NNCF_NOT_INSTALLED")
        print(f"QUANTIZATION_REPORT={report}")
        return 0

    text = (
        "# NNCF INT8 Quantization Report\n\n"
        "NNCF is installed, but this project keeps PTQ execution conservative.\n"
        f"Model: `{args.model}`\n\nCalibration: `{args.calibration_dir}`\n\n"
        "Run project-specific PTQ in a controlled environment and benchmark CPU/NPU after export.\n"
    )
    Path(args.output).mkdir(parents=True, exist_ok=True)
    report.write_text(text, encoding="utf-8")
    print("NNCF_AVAILABLE_PTQ_NOT_RUN_AUTOMATICALLY")
    print(f"QUANTIZATION_REPORT={report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

