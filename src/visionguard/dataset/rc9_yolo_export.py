from __future__ import annotations

import csv
import json
import random
import shutil
import time
from pathlib import Path
from typing import Any


def xyxy_to_yolo(x1: float, y1: float, x2: float, y2: float, w: float, h: float) -> tuple[float, float, float, float]:
    w = max(float(w), 1.0)
    h = max(float(h), 1.0)
    cx = ((float(x1) + float(x2)) / 2.0) / w
    cy = ((float(y1) + float(y2)) / 2.0) / h
    bw = max(0.0, float(x2) - float(x1)) / w
    bh = max(0.0, float(y2) - float(y1)) / h
    return cx, cy, bw, bh


def split_train_val(items: list[Any], val_ratio: float = 0.2) -> tuple[list[Any], list[Any]]:
    rng = random.Random(9)
    shuffled = list(items)
    rng.shuffle(shuffled)
    n_val = int(round(len(shuffled) * max(0.0, min(0.9, float(val_ratio)))))
    return shuffled[n_val:], shuffled[:n_val]


def export_yolo_dataset(session_dir: str | Path, out_dir: str | Path | None = None, allow_pseudo: bool = False, val_ratio: float = 0.2) -> dict[str, Any]:
    session = Path(session_dir)
    export_id = f"yolo_export_{time.strftime('%Y%m%d_%H%M%S')}"
    out = Path(out_dir) if out_dir else Path("datasets/visionguard/yolo_exports") / export_id
    review_path = session / "metadata" / "labels_review.csv"
    frames_path = session / "metadata" / "frames.csv"
    frame_sizes: dict[str, tuple[int, int]] = {}
    if frames_path.exists():
        with frames_path.open("r", newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                try:
                    frame_sizes[row.get("image_path", "")] = (int(float(row.get("width") or 0)), int(float(row.get("height") or 0)))
                except Exception:
                    pass
    rows: list[dict[str, str]] = []
    if review_path.exists():
        with review_path.open("r", newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                status = row.get("human_status", "")
                if status == "accepted" or (allow_pseudo and status in {"unreviewed", "accepted"}):
                    rows.append(row)
    classes = sorted({r.get("class_name", "object") for r in rows if r.get("class_name")})
    class_to_id = {name: idx for idx, name in enumerate(classes)}
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(row.get("image_path", ""), []).append(row)
    train_items, val_items = split_train_val(list(grouped.items()), val_ratio)
    for sub in ("images/train", "images/val", "labels/train", "labels/val"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    labels_count = 0
    images_count = 0
    for split, items in (("train", train_items), ("val", val_items)):
        for image_rel, dets in items:
            src = session / image_rel
            if not src.exists():
                continue
            dst_img = out / "images" / split / src.name
            shutil.copy2(src, dst_img)
            images_count += 1
            width, height = frame_sizes.get(image_rel, (0, 0))
            label_lines = []
            for det in dets:
                try:
                    cls = class_to_id[det.get("class_name", "object")]
                    x1, y1, x2, y2 = [float(det.get(k) or 0) for k in ("x1", "y1", "x2", "y2")]
                    cx, cy, bw, bh = xyxy_to_yolo(x1, y1, x2, y2, width, height)
                    label_lines.append(f"{cls} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
                    labels_count += 1
                except Exception:
                    continue
            (out / "labels" / split / f"{src.stem}.txt").write_text("\n".join(label_lines) + ("\n" if label_lines else ""), encoding="utf-8")
    data_yaml = out / "data.yaml"
    data_yaml.write_text(
        "path: .\ntrain: images/train\nval: images/val\nnames:\n"
        + "\n".join(f"  {idx}: {name}" for name, idx in class_to_id.items())
        + "\n",
        encoding="utf-8",
    )
    summary = {
        "export_path": str(out),
        "images_count": images_count,
        "labels_count": labels_count,
        "pseudo_only": bool(allow_pseudo),
        "manual_ground_truth": False,
        "mAP_verified": False,
        "custom_model_trained": "NO",
        "classes": classes,
    }
    (out / "export_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "README.md").write_text(
        "# VisionGuard RC9 YOLO Export\n\nThis export is training-ready structure only. Pseudo labels are not manual ground truth. Custom model trained = NO. mAP/precision/recall = NOT VERIFIED.\n",
        encoding="utf-8",
    )
    return summary
