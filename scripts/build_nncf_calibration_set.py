#!/usr/bin/env python3
"""Build an unlabeled representative image set for NNCF PTQ calibration."""
from __future__ import annotations

import argparse
import json
import random
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Build NNCF calibration image set. Detection labels are not required.")
    parser.add_argument("--input", default="dataset/raw_v4")
    parser.add_argument("--output", default="dataset/calibration_v4")
    parser.add_argument("--max-samples", type=int, default=300)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    input_root = _root(args.input)
    output_root = _root(args.output)
    if output_root.exists() and any(output_root.iterdir()) and not args.overwrite:
        raise FileExistsError(f"Output exists: {output_root}. Pass --overwrite to reuse it.")
    output_root.mkdir(parents=True, exist_ok=True)
    images = _collect_images(input_root)
    random.shuffle(images)
    selected = images[: max(1, args.max_samples)]
    manifest = []
    for idx, image in enumerate(selected, start=1):
        dst = output_root / f"calib_{idx:06d}.jpg"
        shutil.copy2(image, dst)
        manifest.append({"source": str(image), "path": str(dst)})
    (output_root / "calibration_manifest.json").write_text(json.dumps({"count": len(manifest), "images": manifest}, indent=2), encoding="utf-8")
    print(f"CALIBRATION_DIR={output_root}")
    print(f"CALIBRATION_IMAGES={len(manifest)}")
    return 0


def _collect_images(root: Path) -> list[Path]:
    patterns = ["**/front/*.jpg", "**/left/*.jpg", "**/right/*.jpg", "**/images/**/*.jpg", "**/*.jpg"]
    seen: set[Path] = set()
    images: list[Path] = []
    for pattern in patterns:
        for image in root.glob(pattern):
            resolved = image.resolve()
            if resolved not in seen:
                seen.add(resolved)
                images.append(image)
    return images


def _root(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


if __name__ == "__main__":
    raise SystemExit(main())

