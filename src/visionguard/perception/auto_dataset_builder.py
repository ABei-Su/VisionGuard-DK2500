from __future__ import annotations

import random
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass
class BuildStats:
    images: int = 0
    labels: int = 0
    train: int = 0
    val: int = 0


def build_yolo_dataset(input_root: Path, output_root: Path, *, val_ratio: float = 0.2, overwrite: bool = False) -> BuildStats:
    if output_root.exists() and any(output_root.iterdir()) and not overwrite:
        raise FileExistsError(f"Output exists: {output_root}. Pass --overwrite to replace/add.")
    images_train = output_root / "images" / "train"
    images_val = output_root / "images" / "val"
    labels_train = output_root / "labels" / "train"
    labels_val = output_root / "labels" / "val"
    for directory in (images_train, images_val, labels_train, labels_val):
        directory.mkdir(parents=True, exist_ok=True)
    stats = BuildStats()
    for session in sorted(input_root.glob("*")):
        if not session.is_dir():
            continue
        for camera in ("front", "left", "right"):
            for label_path in sorted((session / "labels" / camera).glob("*.txt")):
                image_path = session / "images" / camera / label_path.with_suffix(".jpg").name
                if not image_path.exists():
                    continue
                split_val = random.random() < val_ratio
                stem = f"{session.name}_{camera}_{label_path.stem}"
                img_dst = (images_val if split_val else images_train) / f"{stem}.jpg"
                lbl_dst = (labels_val if split_val else labels_train) / f"{stem}.txt"
                shutil.copy2(image_path, img_dst)
                shutil.copy2(label_path, lbl_dst)
                stats.images += 1
                stats.labels += 1
                if split_val:
                    stats.val += 1
                else:
                    stats.train += 1
    return stats


def write_data_yaml(output_root: Path, class_names: list[str]) -> None:
    lines = [f"path: {output_root.resolve()}", "train: images/train", "val: images/val", "names:"]
    for idx, name in enumerate(class_names):
        lines.append(f"  {idx}: {name}")
    (output_root / "data.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")

