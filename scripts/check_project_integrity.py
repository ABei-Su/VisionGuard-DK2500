#!/usr/bin/env python3
"""Check RC1 project files without modifying stable code."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.rc1.reporting import write_json, write_markdown


REQUIRED_FILES = [
    "scripts/test_threecam_lidar_coexist.py",
    "scripts/visionguard_hud_threecam_lidar.py",
    "scripts/visionguard_hud_threecam_lidar_yolo.py",
    "scripts/visionguard_operator_console.py",
    "scripts/visionguard_operator_console_v2.py",
    "scripts/visionguard_final_console_v3.py",
    "scripts/visionguard_final_console_v4.py",
    "scripts/visionguard_final_console_rc1.py",
    "scripts/run_rc1_npu_demo.sh",
    "scripts/record_rc1_npu_demo.sh",
    "scripts/health_check_rc1.sh",
    "scripts/acceptance_test_rc1.sh",
    "models/yolov8n_openvino_model/yolov8n.xml",
    "src/visionguard/lidar/tmini_plus.py",
    "src/visionguard/lidar/types.py",
    "configs/visionguard_rc1.yaml",
    "docs/RC1_SOFTWARE_RELEASE.md",
    "docs/RC1_FINAL_SUMMARY_FOR_INTEL_CUP.md",
]

REQUIRED_DIRS = [
    "dataset/raw_v4",
    "dataset/pseudo_v4",
    "dataset/pseudo_v4_filtered",
    "dataset/yolo_pseudo_v4",
    "dataset/calibration_v4",
    "reports",
    "data/demo_recordings",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check VisionGuard RC1 project integrity.")
    parser.add_argument("--output-json", default="reports/project_integrity.json")
    parser.add_argument("--output-md", default="reports/project_integrity.md")
    args = parser.parse_args()

    file_rows = [_file_row(path) for path in REQUIRED_FILES]
    dir_rows = [_dir_row(path) for path in REQUIRED_DIRS]
    ok = all(row["exists"] and row.get("size_bytes", 1) > 0 for row in file_rows) and all(row["exists"] for row in dir_rows)
    payload = {"status": "PASS" if ok else "FAIL", "files": file_rows, "dirs": dir_rows}
    write_json(args.output_json, payload)
    write_markdown(
        args.output_md,
        "Project Integrity",
        [
            ("Status", payload["status"]),
            ("Required Files", _rows_table(file_rows)),
            ("Required Directories", _rows_table(dir_rows)),
        ],
    )
    print(f"PROJECT_INTEGRITY={payload['status']}")
    return 0 if ok else 1


def _file_row(path_text: str) -> dict[str, Any]:
    path = ROOT / path_text
    return {"path": path_text, "exists": path.exists(), "size_bytes": path.stat().st_size if path.exists() and path.is_file() else 0}


def _dir_row(path_text: str) -> dict[str, Any]:
    path = ROOT / path_text
    return {"path": path_text, "exists": path.is_dir(), "entries": len(list(path.iterdir())) if path.is_dir() else 0}


def _rows_table(rows: list[dict[str, Any]]) -> str:
    lines = ["| Path | Exists | Size/Entries |", "| --- | --- | ---: |"]
    for row in rows:
        lines.append(f"| `{row['path']}` | {row['exists']} | {row.get('size_bytes', row.get('entries', 0))} |")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
