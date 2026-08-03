#!/usr/bin/env python3
from __future__ import annotations

import glob
import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DELIVERABLES = ROOT / "deliverables"
PACKAGE = DELIVERABLES / "visionguard_pre_hardware_algorithm_optimized_package.tar.gz"
REQUIRED = [
    "README.md",
    "AGENTS.md",
    "configs/hardware.yaml",
    "docs/project_current_status.md",
    "docs/PROJECT_HANDOFF_SUMMARY.md",
    "docs/openvino_yolo_bringup.md",
    "docs/dk2500_con3_pin_plan.md",
    "docs/visionguard_hardware_wiring_overview.md",
    "docs/visionguard_full_hardware_connection_guide.md",
    "docs/tmini_plus_lidar_bringup.md",
    "docs/updated_hardware_architecture.md",
    "docs/spatial_fusion_design.md",
    "docs/next_tasks.md",
    "docs/code_quality_notes.md",
    "docs/demo_scenarios.md",
    "docs/latest_status_report.txt",
    "data/openvino_yolo_filtered.jpg",
]
OPTIONAL = [
    "data/tmini_plus_lidar_plot.png",
    "data/front_person_close.csv",
    "deliverables/visionguard_answer_demo.mp4",
]


def main() -> int:
    DELIVERABLES.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    for rel in REQUIRED:
        copied.extend(_copy(rel, required=True))
    optional = OPTIONAL + [str(Path(path).relative_to(ROOT)) for path in glob.glob(str(ROOT / "data" / "scenario_*.mp4")) + glob.glob(str(ROOT / "data" / "scenario_*.csv"))]
    for rel in optional:
        copied.extend(_copy(rel, required=False))
    if PACKAGE.exists():
        PACKAGE.unlink()
    with tarfile.open(PACKAGE, "w:gz") as tar:
        for path in sorted(set(copied)):
            if path.exists() and path != PACKAGE:
                tar.add(path, arcname=str(path.relative_to(ROOT)))
    print(f"PASS package created: {PACKAGE.relative_to(ROOT)} {_size_text(PACKAGE)}")
    return 0


def _copy(rel: str, required: bool) -> list[Path]:
    src = ROOT / rel
    if not src.exists():
        print(("FAIL" if required else "WARN") + f" missing: {rel}")
        return []
    dst = DELIVERABLES / src.name
    if src.resolve() != dst.resolve():
        shutil.copy2(src, dst)
        print(f"PASS copied {rel} -> {dst.relative_to(ROOT)} {_size_text(dst)}")
        return [dst]
    print(f"PASS already in deliverables: {rel} {_size_text(src)}")
    return [src]


def _size_text(path: Path) -> str:
    if not path.exists():
        return "missing"
    size = path.stat().st_size
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    return f"{size / 1024:.1f} KB"


if __name__ == "__main__":
    raise SystemExit(main())
