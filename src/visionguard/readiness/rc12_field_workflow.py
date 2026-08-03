from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[3]


def check(root: Path | str = ROOT) -> Dict[str, Any]:
    root = Path(root)
    field_logs = list((root / "logs").glob("**/*field*")) + list((root / "reports").glob("**/*field*"))
    real_candidates = [p for p in field_logs if "demo" not in str(p).lower() and "rc10_3" not in str(p).lower()]
    return {
        "outdoor_g60_first_fix_verified": False,
        "latest_g60_status": "G60_NO_FIX_OR_UNKNOWN_INDOOR",
        "has_real_lat_lon": False,
        "has_outdoor_marker": False,
        "lidar_open_field_verified": False,
        "outdoor_lidar_open_field_verified": False,
        "has_field_lidar_log": bool(real_candidates),
        "field_artifacts_count": len(real_candidates),
        "status": "NOT_VERIFIED",
        "next_required_action": "Run real open-sky G60 first fix and LiDAR open-field validation; demo data does not count.",
    }


def write(data: Dict[str, Any], out_root: Path) -> None:
    _write_pair(data, out_root / "field_readiness.json", out_root / "field_readiness.md", "RC12 Field Readiness")


def _write_pair(data: Dict[str, Any], out_json: Path, out_md: Path, title: str) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    out_md.write_text("# " + title + "\n\n" + "\n".join(f"- {k}: {v}" for k, v in data.items()) + "\n", encoding="utf-8")

