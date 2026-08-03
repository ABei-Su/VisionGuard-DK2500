#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = (
    "safe_cruise",
    "front_person_close",
    "rear_left_vehicle_approaching",
    "rear_right_bicycle_approaching",
    "sudden_front_obstacle",
)


def main() -> int:
    print("Exporting VisionGuard demo scenario videos/CSVs")
    failures = 0
    for scenario in SCENARIOS:
        output = ROOT / "data" / f"scenario_{scenario}.mp4"
        csv_output = ROOT / "data" / f"scenario_{scenario}.csv"
        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "run_scenario_replay.py"),
            "--scenario",
            scenario,
            "--duration",
            "15",
            "--fps",
            "20",
            "--no-hud",
            "--output",
            str(output),
            "--save-csv",
            str(csv_output),
        ]
        print(f"RUN {' '.join(cmd)}")
        result = subprocess.run(cmd, cwd=str(ROOT), text=True, capture_output=True)
        if result.stdout:
            print(result.stdout.rstrip())
        if result.stderr:
            print(result.stderr.rstrip())
        if result.returncode != 0:
            failures += 1
            print(f"WARN failed to export {scenario}; scenario script returned {result.returncode}")
            continue
        if output.exists():
            print(f"PASS {output.relative_to(ROOT)} {_size_text(output)}")
        else:
            print(f"WARN no MP4 for {scenario}; check MP4 encoder support")
        if csv_output.exists():
            print(f"PASS {csv_output.relative_to(ROOT)} {_size_text(csv_output)}")
    if failures:
        print(f"WARN {failures} scenario export(s) failed. Install ffmpeg/GStreamer codecs if MP4 writing is unavailable.")
    return 0


def _size_text(path: Path) -> str:
    size = path.stat().st_size
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    return f"{size / 1024:.1f} KB"


if __name__ == "__main__":
    raise SystemExit(main())
