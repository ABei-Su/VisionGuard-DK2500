from __future__ import annotations

from typing import Any, Dict, List


def demo_scenarios() -> List[Dict[str, Any]]:
    return [
        scenario("clear_path", "Clear path", "Low risk simulated overview"),
        scenario("front_obstacle", "Front obstacle", "Simulated approach for UI demonstration"),
        scenario("pose_tilt_warning", "Pose tilt warning", "Simulated H30 attitude warning"),
        scenario("gnss_fix_demo", "GNSS fix demo", "Synthetic only; not outdoor first fix"),
        scenario("fusion_danger_demo", "Fusion danger demo", "End-to-end simulated risk transition"),
    ]


def scenario(key: str, title: str, note: str) -> Dict[str, Any]:
    return {
        "key": key,
        "title": title,
        "note": note,
        "demo_mode": True,
        "simulated_data": True,
        "not_real_world_validation": True,
    }

