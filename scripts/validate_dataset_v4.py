#!/usr/bin/env python3
"""Validate VisionGuard V4 raw dataset sessions."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.rc1.reporting import write_json, write_markdown


REQUIRED_LIDAR_KEYS = {"nearest_mm", "front_mm", "left_mm", "right_mm", "back_mm"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate VisionGuard raw_v4/raw dataset sessions.")
    parser.add_argument("--input", default="dataset/raw_v4")
    parser.add_argument("--allow-empty", action="store_true")
    parser.add_argument("--output-json", default="reports/dataset_v4_validation.json")
    parser.add_argument("--output-md", default="reports/dataset_v4_validation.md")
    args = parser.parse_args()

    root = _root(args.input)
    sessions = _find_sessions(root)
    results = [_inspect_session(session) for session in sessions]
    warnings: list[str] = []
    ok = True
    if not sessions:
        warnings.append(f"No sessions found under {root}")
        ok = bool(args.allow_empty)
    for row in results:
        if not row["counts_match"] or not row["lidar_keys_ok"]:
            ok = False

    payload = {
        "input": str(root),
        "status": "PASS" if ok else "FAIL",
        "session_count": len(sessions),
        "sessions": results,
        "warnings": warnings,
    }
    write_json(args.output_json, payload)
    write_markdown(
        args.output_md,
        "V4 Dataset Validation",
        [
            ("Status", f"{payload['status']}\n\nSessions: {len(sessions)}"),
            ("Sessions", _session_table(results) if results else "No sessions found."),
            ("Warnings", "\n".join(f"- {item}" for item in warnings) if warnings else "None."),
        ],
    )
    print(f"DATASET_VALIDATION={payload['status']}")
    print(f"SESSIONS={len(sessions)}")
    return 0 if ok else 1


def _root(path: str) -> Path:
    value = Path(path)
    return value if value.is_absolute() else ROOT / value


def _find_sessions(root: Path) -> list[Path]:
    if not root.exists():
        return []
    if (root / "front").is_dir() and (root / "left").is_dir() and (root / "right").is_dir():
        return [root]
    return sorted(path for path in root.iterdir() if path.is_dir() and (path / "front").is_dir())


def _inspect_session(session: Path) -> dict[str, Any]:
    counts = {
        "front": _count_images(session / "front"),
        "left": _count_images(session / "left"),
        "right": _count_images(session / "right"),
        "lidar": len(list((session / "lidar").glob("*.json"))) if (session / "lidar").is_dir() else 0,
    }
    image_counts = [counts["front"], counts["left"], counts["right"]]
    counts_match = len(set(image_counts)) <= 1 and counts["lidar"] in {0, image_counts[0]}
    lidar_keys_ok = _lidar_keys_ok(session / "lidar")
    return {
        "session": str(session),
        "front_images": counts["front"],
        "left_images": counts["left"],
        "right_images": counts["right"],
        "lidar_json": counts["lidar"],
        "metadata": (session / "metadata.json").exists(),
        "counts_match": counts_match,
        "lidar_keys_ok": lidar_keys_ok,
    }


def _count_images(path: Path) -> int:
    if not path.is_dir():
        return 0
    return sum(1 for item in path.iterdir() if item.suffix.lower() in {".jpg", ".jpeg", ".png"})


def _lidar_keys_ok(path: Path) -> bool:
    if not path.is_dir():
        return False
    files = sorted(path.glob("*.json"))
    if not files:
        return False
    try:
        data = json.loads(files[0].read_text(encoding="utf-8"))
    except Exception:
        return False
    return REQUIRED_LIDAR_KEYS.issubset(set(data))


def _session_table(rows: list[dict[str, Any]]) -> str:
    lines = ["| Session | Front | Left | Right | LiDAR | Metadata | Counts | LiDAR keys |", "| --- | ---: | ---: | ---: | ---: | --- | --- | --- |"]
    for row in rows:
        lines.append(
            f"| `{Path(row['session']).name}` | {row['front_images']} | {row['left_images']} | {row['right_images']} | {row['lidar_json']} | "
            f"{row['metadata']} | {row['counts_match']} | {row['lidar_keys_ok']} |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())

