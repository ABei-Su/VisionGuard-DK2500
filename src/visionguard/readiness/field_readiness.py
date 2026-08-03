"""Field readiness checks without claiming field validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


def check_field_readiness(root: str | Path = ".") -> Dict[str, Any]:
    base = Path(root)
    field_logs = list(base.glob("logs/**/*field*")) + list(base.glob("reports/**/*field*"))
    g60_fix_logs = []
    for path in list(base.glob("logs/**/*.txt")) + list(base.glob("reports/**/*.json")):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if "G60_FIRST_FIX" in text or ("G60_FIX" in text and "demo" not in str(path).lower()):
            g60_fix_logs.append(str(path))
    return {
        "outdoor_g60_first_fix_verified": False,
        "latest_g60_status": "G60_NO_FIX_OR_UNKNOWN_INDOOR",
        "real_lat_lon_available": False,
        "outdoor_marker_found": False,
        "outdoor_lidar_open_field_verified": False,
        "open_field_logs_found": [str(p) for p in field_logs if "demo" not in str(p).lower()],
        "field_sessions_found": [],
        "candidate_g60_fix_logs": g60_fix_logs,
        "status": "NOT_VERIFIED",
        "note": "Indoor readiness only. Demo data is excluded from field verification.",
    }


def write_field_readiness(report: Dict[str, Any], out_json: str | Path, out_md: str | Path) -> None:
    jp, mp = Path(out_json), Path(out_md)
    jp.parent.mkdir(parents=True, exist_ok=True)
    mp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    mp.write_text(
        "\n".join(
            [
                "# RC10.3 Field Readiness",
                "",
                f"- Outdoor G60 first fix verified: `{report['outdoor_g60_first_fix_verified']}`",
                f"- Outdoor LiDAR open-field verified: `{report['outdoor_lidar_open_field_verified']}`",
                f"- Real lat/lon available: `{report['real_lat_lon_available']}`",
                f"- Status: `{report['status']}`",
                "",
                "This is a readiness report, not a field validation result.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

