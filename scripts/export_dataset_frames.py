#!/usr/bin/env python3
from __future__ import annotations

import argparse
import random
import shutil
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Export VisionGuard raw sessions or videos into a YOLO-style image/label skeleton.")
    parser.add_argument("--input", default="")
    parser.add_argument("--video", default="")
    parser.add_argument("--output", default="dataset/yolo")
    parser.add_argument("--val-ratio", type=float, default=0.2)
    parser.add_argument("--frame-step", type=int, default=15)
    args = parser.parse_args()

    output = _root(args.output)
    images_train = output / "images" / "train"
    images_val = output / "images" / "val"
    labels_train = output / "labels" / "train"
    labels_val = output / "labels" / "val"
    for directory in (images_train, images_val, labels_train, labels_val):
        directory.mkdir(parents=True, exist_ok=True)

    images = _collect_images(args)
    written = 0
    for idx, src in enumerate(images, start=1):
        split = "val" if random.random() < args.val_ratio else "train"
        name = f"visionguard_{idx:06d}.jpg"
        dst_img = (images_val if split == "val" else images_train) / name
        dst_lbl = (labels_val if split == "val" else labels_train) / name.replace(".jpg", ".txt")
        shutil.copy2(src, dst_img)
        dst_lbl.write_text("", encoding="utf-8")
        written += 1

    if args.video:
        written += _export_video(_root(args.video), images_train, labels_train, start_index=written + 1, frame_step=max(1, args.frame_step))

    data_yaml = output / "data.yaml"
    data_yaml.write_text(
        "\n".join(
            [
                f"path: {output.resolve()}",
                "train: images/train",
                "val: images/val",
                "names:",
                "  0: pedestrian",
                "  1: cyclist",
                "  2: motorcyclist",
                "  3: e_bike",
                "  4: scooter",
                "  5: car",
                "  6: bus",
                "  7: truck",
                "  8: opening_door",
                "  9: static_obstacle",
                "  10: dog",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"YOLO_DATASET={output}")
    print(f"IMAGES_EXPORTED={written}")
    return 0


def _collect_images(args: argparse.Namespace) -> list[Path]:
    if not args.input:
        return []
    root = _root(args.input)
    if root.is_file():
        return [root]
    images: list[Path] = []
    for pattern in ("front/*.jpg", "left/*.jpg", "right/*.jpg", "*.jpg"):
        images.extend(sorted(root.glob(pattern)))
    return images


def _export_video(video: Path, image_dir: Path, label_dir: Path, *, start_index: int, frame_step: int) -> int:
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        return 0
    saved = 0
    frame_index = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frame_index += 1
        if frame_index % frame_step != 0:
            continue
        name = f"visionguard_{start_index + saved:06d}.jpg"
        cv2.imwrite(str(image_dir / name), frame)
        (label_dir / name.replace(".jpg", ".txt")).write_text("", encoding="utf-8")
        saved += 1
    cap.release()
    return saved


def _root(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


if __name__ == "__main__":
    raise SystemExit(main())

