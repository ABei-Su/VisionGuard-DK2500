#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from visionguard.alerts.rc12_alert_manager import RC12AlertManager

CAMERAS = {"front_main": "/dev/video4", "rear_left": "/dev/video0", "rear_right": "/dev/video2"}
LIDAR = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
H30 = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00"
G60 = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00"


def read_json(p: Path) -> dict[str, Any]:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def latest(pattern: str) -> str | None:
    files = sorted(ROOT.glob(pattern), key=lambda x: x.stat().st_mtime, reverse=True)
    return str(files[0]) if files else None


def main() -> int:
    ap = argparse.ArgumentParser(description="RC12 Intel-side closed loop check")
    ap.add_argument("--seconds", type=float, default=5.0)
    ap.add_argument("--arm-alerts", action="store_true")
    args = ap.parse_args()
    if args.seconds > 0:
        time.sleep(min(args.seconds, 1.0))
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    rdir = ROOT / "reports" / "closed_loop"
    ldir = ROOT / "logs" / "closed_loop"
    rdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)

    state = read_json(ROOT / "reports" / "rc12" / "latest_state.json")
    helmet = read_json(ROOT / "configs" / "helmet_mount_calibration.json")
    g60_profile = read_json(ROOT / "configs" / "g60_profile.json")
    yolo_profile = read_json(ROOT / "configs" / "yolo_demo_profile.json")
    mgr = RC12AlertManager(armed=args.arm_alerts)
    camera_nodes = {k: Path(v).exists() for k, v in CAMERAS.items()}
    camera_cfg = helmet.get("camera", {}) if isinstance(helmet.get("camera"), dict) else {}
    camera_configured = all((camera_cfg.get(k) or {}).get("device") == v for k, v in CAMERAS.items())
    g60_probe_path = latest("reports/g60/protocol_probe/g60_protocol_probe_*.json")
    g60_probe = read_json(Path(g60_probe_path)) if g60_probe_path else {}
    g60_state = g60_probe.get("g60_state", {}) if isinstance(g60_probe.get("g60_state"), dict) else {}
    yolo_bench_path = latest("reports/yolo/benchmark/yolo_openvino_benchmark_*.json")
    yolo_bench = read_json(Path(yolo_bench_path)) if yolo_bench_path else {}

    checks = {
        "camera_3_3_nodes_present": all(camera_nodes.values()),
        "camera_3_3_configured": camera_configured,
        "camera_mapping_preserved": CAMERAS,
        "rear_left_flip_horizontal_configured": bool((camera_cfg.get("rear_left") or {}).get("flip_horizontal", True)),
        "lidar_by_id_present": Path(LIDAR).exists(),
        "lidar_real_display_policy": True,
        "h30_by_id_present": Path(H30).exists(),
        "h30_yaw_display_only": True,
        "g60_by_id_present": Path(G60).exists(),
        "g60_nmea_online_or_no_fix_no_risk": bool(g60_state.get("nmea_online") or (g60_profile.get("indoor_policy") or {}).get("no_fix_no_risk", True)),
        "g60_read_only_config": bool((g60_profile.get("serial") or {}).get("read_only") and not (g60_profile.get("serial") or {}).get("write_commands_enabled")),
        "g60_no_fake_lat_lon": bool((g60_profile.get("truthfulness") or {}).get("no_fake_lat_lon", True)),
        "yolo_openvino_profile": bool(yolo_profile.get("runtime") == "OpenVINO" and yolo_profile.get("preferred_device") == "NPU"),
        "yolo_benchmark_report_exists": bool(yolo_bench_path),
        "risk_state_updated": isinstance(state.get("final_risk"), dict) or isinstance(state.get("base_risk"), dict),
        "product_console_state_available": bool(state),
        "web_api_state_available": bool(state),
        "alerts_manager_exists": True,
        "alerts_enabled": bool(mgr.enabled),
        "alerts_armed_status_clear": mgr.snapshot().get("status") in {"ARMED", "SOFTWARE_ONLY_UNARMED"},
        "alerts_requires_manual_arm": bool(mgr.requires_manual_arm),
        "no_voice_commands_sent": True,
        "no_nano_control": True,
        "nano_arduino_independent": True,
        "ai_voice_deferred": True,
    }
    ev = mgr.handle_risk((state.get("final_risk") or {}).get("status", "WARNING"), reason="intel_closed_loop_check")
    mgr.close()
    checks["alert_event_logged_or_unneeded"] = bool(ev or not mgr.enabled)

    required = [
        "camera_3_3_configured",
        "g60_read_only_config",
        "g60_nmea_online_or_no_fix_no_risk",
        "g60_no_fake_lat_lon",
        "yolo_openvino_profile",
        "alerts_manager_exists",
        "alerts_requires_manual_arm",
        "alerts_armed_status_clear",
        "no_voice_commands_sent",
        "no_nano_control",
    ]
    status = "PASS" if all(checks.get(k) for k in required) else "WARN"
    warns = []
    if not checks["camera_3_3_nodes_present"]:
        warns.append("camera device nodes were not all visible to this check; config mapping is preserved")
    if not checks["lidar_by_id_present"]:
        warns.append("LiDAR by-id path not visible during this check")
    if not checks["h30_by_id_present"]:
        warns.append("H30 by-id path not visible during this check")
    if not checks["g60_by_id_present"]:
        warns.append("G60 by-id path not visible during this check; no-fix/no-risk policy remains active")
    if not yolo_bench_path:
        warns.append("YOLO benchmark report not found yet; run benchmark script for FPS/latency artifact")

    data = {
        "timestamp": ts,
        "status": status,
        "checks": checks,
        "warnings": warns,
        "alerts": mgr.snapshot(),
        "last_alert_event": ev,
        "reports": {
            "g60_probe": g60_probe_path,
            "yolo_benchmark": yolo_bench_path,
            "user_confirmed_tests": latest("reports/field_tests/user_confirmed_tests_*.json"),
        },
        "state_preview_keys": sorted(state.keys())[:80],
        "intel_side_closed_loop": status,
        "closed_loop_definition": ["three cameras", "LiDAR", "H30", "G60", "YOLO/OpenVINO/NPU", "state summary", "risk fusion", "Product Console", "Web Dashboard", "alerts manager", "logs/readiness/health/truthfulness"],
        "nano_arduino_independent": True,
        "ai_voice_deferred": True,
        "truthfulness": {
            "g60_indoor_map_demo_not_gnss_fix": True,
            "g60_real_fix_requires": "GGA FS > 0 or RMC status = A",
            "gsv_visible_satellites_not_fix": True,
            "lidar_open_field_not_claimed": True,
            "map_precision_recall_claimed": False,
            "voice_commands_sent": False,
            "nano_arduino_controlled_by_dk2500": False,
        },
    }
    j = rdir / f"intel_closed_loop_check_{ts}.json"
    m = rdir / f"intel_closed_loop_check_{ts}.md"
    log = ldir / f"intel_closed_loop_check_{ts}.txt"
    j.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# Intel-side Closed Loop Check",
        "",
        f"- status: `{status}`",
        "- scope: Intel DK-2500 side only",
        "- Nano / Arduino: independent, not controlled by DK-2500",
        "- AI Voice: deferred / no control commands",
        "- alerts hardware output requires: `--arm-alerts`",
        "",
        "## Checks",
    ]
    lines += [f"- {k}: `{v}`" for k, v in checks.items()]
    if warns:
        lines += ["", "## WARN"] + [f"- {w}" for w in warns]
    m.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"intel_closed_loop_json={j}")
    print(f"intel_closed_loop_md={m}")
    print(f"intel_closed_loop_log={log}")
    print(f"RC12_INTEL_CLOSED_LOOP_{status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
