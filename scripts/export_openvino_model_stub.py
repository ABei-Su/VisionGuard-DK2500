#!/usr/bin/env python3
"""OpenVINO export stub for a trained YOLO model. Does not download or install anything."""
from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate OpenVINO export instructions for a trained YOLO .pt model.")
    parser.add_argument("--trained-model", default="")
    parser.add_argument("--imgsz", type=int, default=640)
    args = parser.parse_args()
    out = ROOT / "reports" / "openvino_export_plan.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not args.trained_model or not Path(args.trained_model).exists():
        text = "No trained model was provided. Custom model export is NOT YET complete.\n"
        print(text.strip())
    else:
        text = f"Suggested export command:\n\n```bash\nyolo export model={args.trained_model} format=openvino imgsz={args.imgsz}\n```\n"
        print("EXPORT_PLAN_READY")
    out.write_text(text, encoding="utf-8")
    print(f"EXPORT_PLAN={out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

