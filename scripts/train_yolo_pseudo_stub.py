#!/usr/bin/env python3
"""Training stub for VisionGuard pseudo-label YOLO dataset. Does not install dependencies."""
from __future__ import annotations

import argparse
import importlib.util
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="YOLO pseudo-label training stub. Recommended on GPU PC, not DK-2500.")
    parser.add_argument("--data", default="dataset/yolo_pseudo_v4/data.yaml")
    parser.add_argument("--model", default="yolov8n.pt")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    command = f"yolo detect train data={args.data} model={args.model} imgsz={args.imgsz} epochs={args.epochs} batch={args.batch}"
    plan = (
        "# VisionGuard Pseudo Training Plan\n\n"
        "Training dependencies are not installed by this script.\n"
        "Recommended: train on a GPU PC/server, then export ONNX/OpenVINO IR.\n\n"
        f"Suggested command:\n\n```bash\n{command}\n```\n"
    )
    out = ROOT / "reports" / "training_plan.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(plan, encoding="utf-8")
    if importlib.util.find_spec("ultralytics") is None:
        print("Training dependencies not installed. This script is a training stub.")
        print(f"TRAINING_PLAN={out}")
        return 0
    if not args.run:
        print("ultralytics is installed, but --run was not passed. No training started.")
        print(f"SUGGESTED_COMMAND={command}")
        return 0
    return subprocess.call(command.split())


if __name__ == "__main__":
    raise SystemExit(main())

