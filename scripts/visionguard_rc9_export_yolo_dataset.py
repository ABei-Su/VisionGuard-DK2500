#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.dataset.rc9_yolo_export import export_yolo_dataset


def main() -> int:
    args = parse_args()
    summary = export_yolo_dataset(args.session, out_dir=args.out, allow_pseudo=args.allow_pseudo, val_ratio=args.val_ratio)
    print(
        "RC9_YOLO_EXPORT_PASS "
        f"export_path={summary['export_path']} pseudo_only={summary['pseudo_only']} "
        f"manual_ground_truth={summary['manual_ground_truth']} images_count={summary['images_count']} "
        f"labels_count={summary['labels_count']} mAP_verified={summary['mAP_verified']}"
    )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export RC9 session to YOLO format without training")
    parser.add_argument("--session", required=True)
    parser.add_argument("--out", default="")
    parser.add_argument("--allow-pseudo", action="store_true")
    parser.add_argument("--val-ratio", type=float, default=0.2)
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
