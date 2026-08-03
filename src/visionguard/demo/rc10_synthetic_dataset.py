"""RC10 synthetic demo dataset generator.

Synthetic sessions are for UI/demo rehearsal only. They are not manual ground
truth, not field validation, and not mAP evidence.
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from typing import Any, Dict

from .rc10_demo_state import demo_snapshot


def generate_demo_dataset(
    scenario: str,
    seconds: float,
    out_root: str | Path,
    hz: float = 5.0,
) -> Dict[str, Any]:
    root = Path(out_root)
    session_id = f"rc10_demo_{scenario}_{time.strftime('%Y%m%d_%H%M%S')}"
    session = root / session_id
    meta = session / "metadata"
    meta.mkdir(parents=True, exist_ok=True)
    rows = []
    count = max(1, int(float(seconds) * max(1.0, float(hz))))
    for i in range(count):
        elapsed = i / max(1.0, float(hz))
        state = demo_snapshot(elapsed, scenario)
        rows.append({
            "timestamp_s": f"{time.time() + elapsed:.6f}",
            "elapsed_s": f"{elapsed:.3f}",
            "scenario": scenario,
            "simulated_data": True,
            "not_real_world_validation": True,
            "base_risk_status": state["base_risk"]["status"],
            "final_risk_status": state["final_risk"]["status"],
            "risk_sources": "+".join(state["risk_sources"]),
            "lidar_nearest_mm": state["lidar"]["nearest_mm"],
            "h30_pitch_deg": state["h30"]["pitch_deg"],
            "h30_roll_deg": state["h30"]["roll_deg"],
            "h30_yaw_deg": state["h30"]["yaw_deg"],
            "g60_status": state["g60"]["status"],
            "g60_fix_valid": state["g60"]["fix_valid"],
            "g60_latitude_deg": state["g60"]["latitude_deg"],
            "g60_longitude_deg": state["g60"]["longitude_deg"],
            "yolo_detections_count": state["yolo"]["detections_count"],
        })
    csv_path = meta / "demo_states.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    session_json = {
        "session_id": session_id,
        "scenario": scenario,
        "seconds": seconds,
        "samples": len(rows),
        "demo_mode": True,
        "simulated_data": True,
        "not_real_world_validation": True,
        "manual_ground_truth": False,
        "custom_model_trained": False,
        "map_precision_recall_verified": False,
    }
    (meta / "session.json").write_text(json.dumps(session_json, indent=2), encoding="utf-8")
    (session / "README.md").write_text(
        "# RC10 Synthetic Demo Session\n\n"
        "This session is synthetic/simulated. It is not field validation, not "
        "manual ground truth, not a training result, and not mAP/precision/recall evidence.\n",
        encoding="utf-8",
    )
    return {"session_path": str(session), "csv_path": str(csv_path), **session_json}

