from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore
    np = None  # type: ignore


REVIEW_FIELDS = [
    "image_path",
    "camera",
    "timestamp",
    "class_id",
    "class_name",
    "confidence",
    "x1",
    "y1",
    "x2",
    "y2",
    "pseudo_label_source",
    "human_status",
    "reviewer",
    "notes",
    "auto_accepted",
    "manual_ground_truth",
]


def load_detections(session_dir: str | Path) -> list[dict[str, str]]:
    path = Path(session_dir) / "metadata" / "detections.csv"
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def build_review_csv(
    session_dir: str | Path,
    min_conf: float = 0.0,
    class_filter: Iterable[str] | None = None,
    auto_accept_min_conf: float | None = None,
) -> Path:
    root = Path(session_dir)
    classes = {c.strip() for c in class_filter or [] if c.strip()}
    rows: list[dict[str, str]] = []
    for det in load_detections(root):
        try:
            conf = float(det.get("confidence") or 0.0)
        except Exception:
            conf = 0.0
        if conf < min_conf:
            continue
        if classes and det.get("class_name") not in classes:
            continue
        auto = bool(auto_accept_min_conf is not None and conf >= float(auto_accept_min_conf))
        rows.append(
            {
                "image_path": det.get("image_path", ""),
                "camera": det.get("camera", ""),
                "timestamp": det.get("timestamp", ""),
                "class_id": det.get("class_id", ""),
                "class_name": det.get("class_name", ""),
                "confidence": det.get("confidence", ""),
                "x1": det.get("x1", ""),
                "y1": det.get("y1", ""),
                "x2": det.get("x2", ""),
                "y2": det.get("y2", ""),
                "pseudo_label_source": det.get("pseudo_label_source", "YOLO_BASELINE_TEACHER"),
                "human_status": "accepted" if auto else "unreviewed",
                "reviewer": "auto_threshold" if auto else "",
                "notes": "auto accepted pseudo label; not manual ground truth" if auto else "",
                "auto_accepted": str(auto),
                "manual_ground_truth": "False",
            }
        )
    out = root / "metadata" / "labels_review.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=REVIEW_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return out


def make_pseudo_label_contact_sheet(session_dir: str | Path, max_items: int = 24) -> Path | None:
    if cv2 is None or np is None:
        return None
    root = Path(session_dir)
    rows = load_detections(root)[:max_items]
    thumbs = []
    for det in rows:
        image_path = root / det.get("image_path", "")
        img = cv2.imread(str(image_path))
        if img is None:
            continue
        try:
            x1, y1, x2, y2 = [int(float(det.get(k) or 0)) for k in ("x1", "y1", "x2", "y2")]
            cv2.rectangle(img, (x1, y1), (x2, y2), (0, 220, 120), 2)
            cv2.putText(img, det.get("class_name", "pseudo"), (x1, max(20, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 220, 120), 2)
        except Exception:
            pass
        thumbs.append(cv2.resize(img, (320, 180)))
    if not thumbs:
        return None
    while len(thumbs) % 4:
        thumbs.append(np.zeros((180, 320, 3), dtype=np.uint8))
    rows_img = [np.hstack(thumbs[i : i + 4]) for i in range(0, len(thumbs), 4)]
    sheet = np.vstack(rows_img)
    out = root / "preview" / "pseudo_labels_contact_sheet.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), sheet)
    return out
