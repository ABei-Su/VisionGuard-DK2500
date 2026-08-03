"""Synthetic RC10 demo state.

Demo data is explicitly simulated and must not be treated as validation,
ground truth, outdoor GNSS first fix, mAP, or product certification.
"""

from __future__ import annotations

import math
import time
from typing import Any, Dict

from visionguard.web.rc10_state import known_limits, truthfulness_flags


SCENARIOS = [
    "clear_path",
    "front_obstacle",
    "left_close_obstacle",
    "pose_tilt_warning",
    "gnss_fix_demo",
    "yolo_detection_demo",
    "fusion_danger_demo",
]


def demo_snapshot(elapsed_s: float = 0.0, scenario: str = "fusion_danger_demo") -> Dict[str, Any]:
    t = float(elapsed_s)
    wave = math.sin(t * 0.8)
    obstacle = scenario in {"front_obstacle", "fusion_danger_demo"} or (scenario == "clear_path" and False)
    pose_warn = scenario in {"pose_tilt_warning", "fusion_danger_demo"}
    gnss_fix = scenario in {"gnss_fix_demo", "fusion_danger_demo"}
    yolo_demo = scenario in {"yolo_detection_demo", "fusion_danger_demo"}
    nearest = int(420 + 120 * wave) if obstacle else int(1800 + 180 * wave)
    base = "DANGER" if obstacle and nearest < 550 else "OK"
    final = "DANGER" if base == "DANGER" else ("WARNING" if pose_warn else "OK")
    pitch = 31.0 + 3.0 * wave if pose_warn else 3.0 + wave
    roll = -4.0 + 2.0 * math.cos(t * 0.6)
    speed = 3.2 if gnss_fix else None
    return {
        "timestamp": time.time(),
        "elapsed_s": round(t, 2),
        "mode": "DEMO",
        "page": "overview",
        "demo_mode": True,
        "base_risk": {"status": base, "score": 1.0 if base == "DANGER" else 0.0},
        "final_risk": {"status": final, "score": 1.0 if final == "DANGER" else (0.35 if final == "WARNING" else 0.0)},
        "risk_sources": ["SIMULATED_DEMO", f"SCENARIO_{scenario.upper()}", "H30_YAW_DISPLAY_ONLY", "G60_COURSE_DISPLAY_ONLY"],
        "cameras": {
            "front_main": {"opened": True, "fps": 15.0, "age_ms": 20.0, "device": "/dev/video0"},
            "rear_left": {"opened": True, "fps": 15.0, "age_ms": 24.0, "device": "/dev/video2"},
            "rear_right": {"opened": True, "fps": 15.0, "age_ms": 22.0, "device": "/dev/video4"},
        },
        "lidar": {
            "opened": True,
            "status": base,
            "nearest_mm": nearest,
            "front_mm": nearest,
            "left_mm": 1350,
            "right_mm": 1480,
            "back_mm": 2600,
            "packets": int(100 + t * 60),
            "points": int(4000 + t * 1200),
            "age_ms": 10.0,
        },
        "h30": {
            "opened": True,
            "status": "H30_OK",
            "valid": True,
            "pitch_deg": round(pitch, 2),
            "roll_deg": round(roll, 2),
            "yaw_deg": round(-42.0 + t, 2),
            "accel_norm": 9.78,
            "quat_norm": 1.0,
            "valid_rate": 1.0,
            "pose_status": "WARN" if pose_warn else "OK",
            "pose_score": 0.35 if pose_warn else 0.0,
            "yaw_display_only": True,
            "alert_enabled": False,
        },
        "g60": {
            "opened": True,
            "status": "G60_FIX" if gnss_fix else "G60_NO_FIX",
            "fix_valid": gnss_fix,
            "latitude_deg": 39.9900 + t * 0.00001 if gnss_fix else None,
            "longitude_deg": 116.3000 + t * 0.00001 if gnss_fix else None,
            "speed_mps": speed,
            "course_deg": 87.0 if gnss_fix else None,
            "num_satellites": 8 if gnss_fix else 0,
            "satellites_in_view": 14 if gnss_fix else 0,
            "hdop": 1.2 if gnss_fix else 25.5,
            "antenna_status": "ANTENNA OK",
            "no_fix_no_risk": True,
            "course_display_only": True,
            "alert_enabled": False,
        },
        "yolo": {
            "mode": "mock",
            "device": "DEMO",
            "real_available": False,
            "fps": 8.0,
            "latency_ms": 22.0,
            "detections_count": 2 if yolo_demo else 0,
            "model": "demo_synthetic",
            "error": "",
        },
        "voice": {
            "usb_present": True,
            "candidate_port": "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0",
            "readable_baud": [],
            "protocol_confirmed": False,
            "read_only": True,
            "commands_sent": False,
            "status": "VOICE_USB_DEMO_READ_ONLY",
        },
        "recording": {"enabled": False, "path": "", "samples_recorded": 0},
        "performance": {"ui_fps": 20.0, "loop_latency_ms": 4.0},
        "truthfulness": truthfulness_flags(mode="demo", demo_mode=True),
        "known_limits": known_limits(),
        "alerts": {"enabled": False, "stm32_connected_to_dk2500": False},
    }
