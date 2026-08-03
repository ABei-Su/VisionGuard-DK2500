#!/usr/bin/env python3
"""Validate VisionGuard demo recording files."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.rc1.reporting import write_json, write_markdown


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate demo mp4/jpg recording artifacts.")
    parser.add_argument("--input", default="data/demo_recordings")
    parser.add_argument("--allow-empty", action="store_true")
    parser.add_argument("--output-json", default="reports/recording_validation.json")
    parser.add_argument("--output-md", default="reports/recording_validation.md")
    args = parser.parse_args()

    root = _root(args.input)
    files = sorted([*root.glob("*.mp4"), *root.glob("*.avi"), *root.glob("*.jpg"), *root.glob("*.jpeg"), *root.glob("*.png")]) if root.exists() else []
    rows = [_inspect(path) for path in files]
    ok = bool(rows) or args.allow_empty
    if any(row["size_bytes"] <= 0 for row in rows):
        ok = False
    payload = {"input": str(root), "status": "PASS" if ok else "FAIL", "files": rows, "file_count": len(rows)}
    write_json(args.output_json, payload)
    write_markdown(args.output_md, "Recording Validation", [("Status", payload["status"]), ("Files", _table(rows) if rows else "No recordings found.")])
    print(f"RECORDING_VALIDATION={payload['status']}")
    print(f"FILES={len(rows)}")
    return 0 if ok else 1


def _root(path: str) -> Path:
    value = Path(path)
    return value if value.is_absolute() else ROOT / value


def _inspect(path: Path) -> dict[str, Any]:
    row: dict[str, Any] = {"path": str(path), "name": path.name, "size_bytes": path.stat().st_size}
    if path.suffix.lower() in {".mp4", ".avi"}:
        try:
            import cv2

            cap = cv2.VideoCapture(str(path))
            row.update(
                {
                    "frame_count": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
                    "fps": float(cap.get(cv2.CAP_PROP_FPS)),
                    "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                    "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                    "open_ok": bool(cap.isOpened()),
                }
            )
            cap.release()
        except Exception as exc:
            row["video_error"] = str(exc)
    return row


def _table(rows: list[dict[str, Any]]) -> str:
    lines = ["| File | Size | Frames | FPS | Resolution |", "| --- | ---: | ---: | ---: | --- |"]
    for row in rows:
        res = f"{row.get('width', '-') }x{row.get('height', '-')}" if "width" in row else "-"
        lines.append(f"| `{row['name']}` | {row['size_bytes']} | {row.get('frame_count', '-')} | {row.get('fps', '-')} | {res} |")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())

