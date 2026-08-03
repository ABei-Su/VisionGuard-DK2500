#!/usr/bin/env python3
"""Filter pseudo labels using temporal consistency and LiDAR consistency heuristics."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

import sys
sys.path.insert(0, str(ROOT / "src"))

from visionguard.fusion.lidar_camera_consistency import is_lidar_camera_consistent
from visionguard.perception.pseudo_label_filter import PseudoLabelQualityFilter, match_track_hits


def main() -> int:
    parser = argparse.ArgumentParser(description="Filter VisionGuard pseudo labels; pseudo labels are not ground truth.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", default="")
    parser.add_argument("--warn-mm", type=float, default=1000.0)
    parser.add_argument("--keep-score", type=float, default=60.0)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    input_dir = _root(args.input)
    output_dir = _root(args.output) if args.output else ROOT / "dataset" / "pseudo_v4_filtered" / input_dir.name
    if output_dir.exists() and any(output_dir.iterdir()) and not args.overwrite:
        raise FileExistsError(f"Output exists: {output_dir}. Pass --overwrite to reuse it.")
    output_dir.mkdir(parents=True, exist_ok=True)

    quality = PseudoLabelQualityFilter(keep_score=args.keep_score)
    stats = {"original": 0, "kept": 0, "rejected": 0, "lidar_consistent": 0, "per_class": {}, "per_camera": {}, "reasons": {}}
    for camera in ("front", "left", "right"):
        previous: list[dict] = []
        for json_path in sorted((input_dir / "pseudo_json" / camera).glob("*.json")):
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            labels = payload.get("labels", [])
            hits = match_track_hits(labels, previous)
            kept_lines: list[str] = []
            kept_labels: list[dict] = []
            for label, track_hits in zip(labels, hits):
                lidar_consistent = _lidar_consistent_for(input_dir, camera, json_path.stem, args.warn_mm)
                decision = quality.score_label(label, track_hits=track_hits, lidar_consistent=lidar_consistent)
                label["quality_score"] = decision.score
                label["quality_reasons"] = decision.reasons
                stats["original"] += 1
                if lidar_consistent:
                    stats["lidar_consistent"] += 1
                if decision.keep:
                    kept_lines.append(_label_to_line(label))
                    kept_labels.append(label)
                    stats["kept"] += 1
                    stats["per_class"][label["class_name"]] = stats["per_class"].get(label["class_name"], 0) + 1
                    stats["per_camera"][camera] = stats["per_camera"].get(camera, 0) + 1
                else:
                    stats["rejected"] += 1
                    reason = decision.reasons[-1] if decision.reasons else "rejected"
                    stats["reasons"][reason] = stats["reasons"].get(reason, 0) + 1
            previous = labels
            _write_filtered_frame(input_dir, output_dir, camera, json_path.stem, kept_lines, kept_labels, payload)

    report = {"input": str(input_dir), "output": str(output_dir), "stats": stats, "warning": "Filtered pseudo labels are still not ground truth."}
    (output_dir / "filtered_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (output_dir / "filtered_report.md").write_text(_report_md(report), encoding="utf-8")
    print(f"FILTERED_OUTPUT={output_dir}")
    print(f"ORIGINAL={stats['original']} KEPT={stats['kept']} REJECTED={stats['rejected']} LIDAR_CONSISTENT={stats['lidar_consistent']}")
    return 0


def _write_filtered_frame(input_dir: Path, output_dir: Path, camera: str, stem: str, lines: list[str], labels: list[dict], payload: dict) -> None:
    for sub in ("images", "labels", "pseudo_json"):
        (output_dir / sub / camera).mkdir(parents=True, exist_ok=True)
    image_src = input_dir / "images" / camera / f"{stem}.jpg"
    if image_src.exists():
        shutil.copy2(image_src, output_dir / "images" / camera / f"{stem}.jpg")
    (output_dir / "labels" / camera / f"{stem}.txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    payload = dict(payload)
    payload["labels"] = labels
    payload["filter_note"] = "Filtered pseudo labels are still not ground truth."
    (output_dir / "pseudo_json" / camera / f"{stem}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _lidar_consistent_for(input_dir: Path, camera: str, stem: str, warn_mm: float) -> bool:
    raw_name = input_dir.name
    raw_dir = ROOT / "dataset" / "raw" / raw_name / "lidar" / f"{stem}.json"
    raw_v4_dir = ROOT / "dataset" / "raw_v4" / raw_name / "lidar" / f"{stem}.json"
    path = raw_dir if raw_dir.exists() else raw_v4_dir
    if not path.exists():
        return False
    try:
        lidar = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return False
    return is_lidar_camera_consistent(camera, lidar.get("active_sector"), lidar.get("sector_distance_mm") or lidar.get("nearest_mm"), warn_mm)


def _label_to_line(label: dict) -> str:
    x, y, w, h = label.get("bbox_yolo", (0, 0, 0, 0))
    return f"{int(label.get('training_class_id', 0))} {float(x):.6f} {float(y):.6f} {float(w):.6f} {float(h):.6f}"


def _report_md(report: dict) -> str:
    stats = report["stats"]
    return (
        "# Filtered Pseudo Label Report\n\n"
        "Filtered pseudo labels are still not ground truth.\n\n"
        f"- original label count: `{stats['original']}`\n"
        f"- filtered label count: `{stats['kept']}`\n"
        f"- rejected count: `{stats['rejected']}`\n"
        f"- LiDAR-consistent count: `{stats['lidar_consistent']}`\n"
        f"- per-class count: `{stats['per_class']}`\n"
        f"- per-camera count: `{stats['per_camera']}`\n"
        f"- rejected reasons: `{stats['reasons']}`\n"
    )


def _root(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


if __name__ == "__main__":
    raise SystemExit(main())

