from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[3]

def write_report(data: Dict[str, Any], out_json: Path, out_md: Path, title: str) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# {title}", ""] + [f"- {k}: {v}" for k, v in data.items() if not isinstance(v, (dict, list))]
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

def check(root: Path | str = ROOT) -> Dict[str, Any]:
    root = Path(root)
    logs = list((root / "logs").glob("**/*g60*")) + list((root / "reports").glob("**/*field*"))
    return {
        "outdoor_g60_first_fix_verified": False,
        "outdoor_lidar_open_field_verified": False,
        "real_lat_lon_available": False,
        "outdoor_marker_found": False,
        "outdoor_validation_report_found": False,
        "candidate_logs_count": len(logs),
        "status": "NOT_VERIFIED",
        "note": "Indoor/Demo evidence is not field validation.",
    }

def write(data: Dict[str, Any], out_root: Path) -> None:
    write_report(data, out_root / "field_readiness.json", out_root / "field_readiness.md", "RC11 Field Readiness")
