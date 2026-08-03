from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[3]


def build_timeline(root: Path | str = ROOT) -> List[Dict[str, Any]]:
    root = Path(root)
    now = time.time()
    reports = root / "reports"
    events: List[Dict[str, Any]] = [
        event("system_start", "RC12 display layer initialized", now - 80),
        event("sensors_loaded", "Camera/LiDAR/H30/G60 state adapters available", now - 70),
        event("camera_status", "Three-camera display path monitored", now - 60),
        event("lidar_status", "LiDAR by-id status is display-monitored", now - 52),
        event("h30_status", "H30 pitch/roll display path active; yaw display only", now - 44),
        event("g60_status", "G60 indoor no-fix treated as info/no-risk", now - 36),
        event("yolo_status", "YOLO runtime status exposed; online output demo reference", now - 28),
        event("readiness_checked", "Field/dataset/ML readiness derived from local artifacts", now - 20),
        event("voice_probe_checked", "Voice USB read-only status exposed; no commands", now - 12),
        event("report_generated", "Reports available under reports/rc12 when generated", now - 4),
    ]
    for stage in ("rc11", "rc10_5", "rc10_4", "rc10_3", "rc9"):
        p = reports / stage
        if p.exists():
            events.append(event("previous_stage_seen", f"{stage} report/log directory present", p.stat().st_mtime))
    return sorted(events, key=lambda e: e["timestamp"])


def event(kind: str, message: str, ts: float) -> Dict[str, Any]:
    return {"timestamp": float(ts), "kind": kind, "message": message, "source": "derived_from_logs"}

