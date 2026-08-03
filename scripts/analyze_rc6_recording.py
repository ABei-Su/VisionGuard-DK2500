#!/usr/bin/env python3
"""Analyze RC6 recording CSV files without opening hardware."""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

NUMERIC_FIELDS = [
    "h30_pitch_deg", "h30_roll_deg", "h30_yaw_deg", "h30_pose_score",
    "g60_num_satellites", "g60_satellites_in_view", "g60_context_score",
    "lidar_nearest_mm", "lidar_front_mm", "lidar_left_mm", "lidar_right_mm", "lidar_back_mm",
    "lidar_packets", "lidar_points",
]
REQUIRED_FIELDS = [
    "timestamp_s", "h30_valid", "h30_pitch_deg", "h30_roll_deg", "h30_yaw_deg", "h30_pose_status",
    "g60_status", "g60_fix_valid", "g60_antenna_status", "base_risk_status", "final_risk_status", "risk_sources",
    "lidar_nearest_mm",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze an RC6 recording CSV.")
    parser.add_argument("--csv", required=True)
    parser.add_argument("--out-dir", default="reports/rc6_2")
    parser.add_argument("--print-summary", action="store_true")
    parser.add_argument("--export-json", action="store_true")
    parser.add_argument("--export-md", action="store_true")
    args = parser.parse_args()

    csv_path = Path(args.csv)
    if not csv_path.is_absolute():
        csv_path = ROOT / csv_path
    rows = _read_rows(csv_path)
    summary = analyze(rows, csv_path)

    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    base = csv_path.stem
    json_path = out_dir / f"{base}_summary.json"
    md_path = out_dir / f"{base}_summary.md"
    if args.export_json:
        json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.export_md:
        md_path.write_text(_markdown(summary), encoding="utf-8")
    if args.print_summary:
        print(_plain(summary))
    print(f"summary_json={json_path if args.export_json else 'not_requested'}")
    print(f"summary_md={md_path if args.export_md else 'not_requested'}")
    return 0


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def analyze(rows: list[dict[str, str]], path: Path) -> dict[str, Any]:
    fields = set(rows[0].keys()) if rows else set()
    missing_fields = [name for name in REQUIRED_FIELDS if name not in fields]
    timestamps = [_float(row.get("timestamp_s")) for row in rows]
    timestamps = [v for v in timestamps if v is not None]
    duration = (max(timestamps) - min(timestamps)) if len(timestamps) >= 2 else 0.0
    empty_values = sum(1 for row in rows for value in row.values() if value in (None, ""))
    risk_sources_counter: Counter[str] = Counter()
    for row in rows:
        for source in str(row.get("risk_sources", "")).split("+"):
            source = source.strip()
            if source:
                risk_sources_counter[source] += 1
    summary = {
        "csv": str(path),
        "total_samples": len(rows),
        "time_start": min(timestamps) if timestamps else None,
        "time_end": max(timestamps) if timestamps else None,
        "duration_s": duration,
        "missing_fields": missing_fields,
        "empty_values_count": empty_values,
        "h30": {
            "valid_rate": _bool_rate(rows, "h30_valid"),
            "pitch": _stats(rows, "h30_pitch_deg"),
            "roll": _stats(rows, "h30_roll_deg"),
            "yaw": _stats(rows, "h30_yaw_deg"),
            "pose_status_counts": _counts(rows, "h30_pose_status"),
            "pose_warn_count": sum(1 for row in rows if "H30_POSE_WARN" in row.get("risk_sources", "")),
            "pose_danger_count": sum(1 for row in rows if "H30_POSE_DANGER" in row.get("risk_sources", "")),
        },
        "g60": {
            "fix_valid_samples": sum(1 for row in rows if _truthy(row.get("g60_fix_valid"))),
            "fix_valid_rate": _bool_rate(rows, "g60_fix_valid"),
            "latest_antenna_status": _latest_nonempty(rows, "g60_antenna_status"),
            "satellites": _stats(rows, "g60_num_satellites"),
            "satellites_in_view": _stats(rows, "g60_satellites_in_view"),
            "g60_no_fix_samples": sum(1 for row in rows if "NO_FIX" in row.get("g60_status", "") or row.get("g60_context_status") == "NO_FIX"),
            "g60_fix_samples": sum(1 for row in rows if row.get("g60_status") == "G60_FIX"),
        },
        "lidar": {
            "nearest": _stats(rows, "lidar_nearest_mm"),
            "front_min": _min(rows, "lidar_front_mm"),
            "left_min": _min(rows, "lidar_left_mm"),
            "right_min": _min(rows, "lidar_right_mm"),
            "back_min": _min(rows, "lidar_back_mm"),
            "packets": _range(rows, "lidar_packets"),
            "points": _range(rows, "lidar_points"),
        },
        "risk": {
            "base_status_counts": _counts(rows, "base_risk_status"),
            "final_status_counts": _counts(rows, "final_risk_status"),
            "risk_sources_counts": dict(risk_sources_counter),
            "h30_contribution_seen": any(src.startswith("H30_") for src in risk_sources_counter),
            "g60_contribution_seen": any(src.startswith("G60_") for src in risk_sources_counter),
        },
        "recording": {"missing_fields": missing_fields, "empty_values_count": empty_values},
    }
    return summary


def _float(value: Any) -> float | None:
    try:
        if value in (None, ""):
            return None
        return float(value)
    except Exception:
        return None


def _values(rows: list[dict[str, str]], field: str) -> list[float]:
    return [v for v in (_float(row.get(field)) for row in rows) if v is not None]


def _stats(rows: list[dict[str, str]], field: str) -> dict[str, float | None]:
    vals = _values(rows, field)
    if not vals:
        return {"min": None, "max": None, "mean": None}
    return {"min": min(vals), "max": max(vals), "mean": statistics.fmean(vals)}


def _min(rows: list[dict[str, str]], field: str) -> float | None:
    vals = _values(rows, field)
    return min(vals) if vals else None


def _range(rows: list[dict[str, str]], field: str) -> dict[str, float | None]:
    vals = _values(rows, field)
    return {"min": min(vals), "max": max(vals)} if vals else {"min": None, "max": None}


def _counts(rows: list[dict[str, str]], field: str) -> dict[str, int]:
    return dict(Counter(row.get(field, "") or "EMPTY" for row in rows))


def _truthy(value: Any) -> bool:
    return str(value).strip().lower() in ("true", "1", "yes", "y")


def _bool_rate(rows: list[dict[str, str]], field: str) -> float:
    return sum(1 for row in rows if _truthy(row.get(field))) / len(rows) if rows else 0.0


def _latest_nonempty(rows: list[dict[str, str]], field: str) -> str:
    for row in reversed(rows):
        value = row.get(field, "")
        if value:
            return value
    return ""


def _plain(summary: dict[str, Any]) -> str:
    lines = [
        f"csv={summary['csv']}",
        f"total_samples={summary['total_samples']} duration_s={summary['duration_s']:.2f}",
        f"h30_valid_rate={summary['h30']['valid_rate']:.3f}",
        f"g60_fix_valid_rate={summary['g60']['fix_valid_rate']:.3f} latest_antenna_status={summary['g60']['latest_antenna_status']}",
        f"lidar_nearest_min={summary['lidar']['nearest']['min']} lidar_nearest_mean={summary['lidar']['nearest']['mean']}",
        f"base_risk_status_counts={summary['risk']['base_status_counts']}",
        f"final_risk_status_counts={summary['risk']['final_status_counts']}",
        f"risk_sources_counts={summary['risk']['risk_sources_counts']}",
        f"missing_fields={summary['missing_fields']}",
    ]
    return "\n".join(lines)


def _markdown(summary: dict[str, Any]) -> str:
    return "\n".join([
        f"# RC6 Recording Summary",
        "",
        f"- CSV: `{summary['csv']}`",
        f"- Samples: {summary['total_samples']}",
        f"- Duration: {summary['duration_s']:.2f}s",
        f"- H30 valid rate: {summary['h30']['valid_rate']:.3f}",
        f"- G60 fix valid rate: {summary['g60']['fix_valid_rate']:.3f}",
        f"- Latest antenna: {summary['g60']['latest_antenna_status']}",
        f"- LiDAR nearest min/mean/max: {summary['lidar']['nearest']}",
        f"- Base risk counts: `{summary['risk']['base_status_counts']}`",
        f"- Final risk counts: `{summary['risk']['final_status_counts']}`",
        f"- Risk source counts: `{summary['risk']['risk_sources_counts']}`",
        f"- Missing fields: `{summary['missing_fields']}`",
        "",
        "This is an engineering summary, not a ground-truth performance evaluation.",
    ])


if __name__ == "__main__":
    raise SystemExit(main())
