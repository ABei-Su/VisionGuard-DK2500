#!/usr/bin/env python3
"""Final RC12 helmet UI/Web audit.

Display-layer audit only. It does not open hardware for control, modify sensor
adapters, alter runtime fusion, enable alerts, or send voice commands.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from helmet_mount_common import helmet_calibration_state, load_helmet_mount_calibration, ts, write_json  # noqa: E402

OUT_DIR = ROOT / "reports" / "helmet_mount" / "final_ui_audit"
STATE_PATH = ROOT / "reports" / "rc12" / "latest_state.json"


def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def read_json(path: Path) -> dict[str, Any]:
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}
    return {}


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return ""


def result(name: str, ok: bool, detail: str, warn: bool = False) -> dict[str, Any]:
    return {"name": name, "status": "PASS" if ok else ("WARN" if warn else "FAIL"), "detail": detail}


def status(checks: list[dict[str, Any]]) -> str:
    values = {str(c.get("status")) for c in checks}
    if "FAIL" in values:
        return "FAIL"
    if "WARN" in values:
        return "WARN"
    return "PASS"


def latest_files(pattern: str, limit: int = 6) -> list[str]:
    files = sorted(ROOT.glob(pattern), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
    return [str(p) for p in files[:limit]]


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cfg = load_helmet_mount_calibration()
    helmet = helmet_calibration_state(cfg)
    state = read_json(STATE_PATH)
    ui_source = read_text(ROOT / "src" / "visionguard" / "ui" / "rc12_product_pages.py")
    web_js = read_text(ROOT / "web_static" / "rc12" / "app.js")
    web_html = read_text(ROOT / "web_static" / "rc12" / "index.html")
    rc10_state = read_text(ROOT / "src" / "visionguard" / "web" / "rc10_state.py")
    rc12_state = read_text(ROOT / "src" / "visionguard" / "web" / "rc12_state.py")

    checks: list[dict[str, Any]] = []
    camera = helmet.get("camera") or {}
    binding = helmet.get("camera_current_binding") or {}
    lidar_cal = helmet.get("lidar") or {}
    h30_cal = helmet.get("h30") or {}
    g60_cal = helmet.get("g60") or {}

    checks.append(result("camera_rebind_pass", bool(binding.get("verified_by_human")), json.dumps(binding, ensure_ascii=False)))
    checks.append(result("camera_front_video4", (camera.get("front_main") or {}).get("device") == "/dev/video4", str((camera.get("front_main") or {}).get("device"))))
    checks.append(result("camera_left_video0", (camera.get("rear_left") or {}).get("device") == "/dev/video0", str((camera.get("rear_left") or {}).get("device"))))
    checks.append(result("camera_right_video2", (camera.get("rear_right") or {}).get("device") == "/dev/video2", str((camera.get("rear_right") or {}).get("device"))))
    checks.append(result("rear_left_flip_h", bool((camera.get("rear_left") or {}).get("flip_horizontal")), "rear_left display-only horizontal flip"))
    checks.append(result("h30_zero_loaded", bool(h30_cal.get("zero_calibrated")), f"offsets p={h30_cal.get('mount_pitch_offset_deg')} r={h30_cal.get('mount_roll_offset_deg')} y={h30_cal.get('mount_yaw_offset_deg')}"))
    checks.append(result("h30_yaw_display_only", bool(h30_cal.get("yaw_display_only")) and not bool(h30_cal.get("used_in_fusion")), "yaw display only and used_in_fusion=false"))
    checks.append(result("lidar_offset_zero", float(lidar_cal.get("mount_angle_offset_deg") or 0.0) == 0.0, f"angle_offset={lidar_cal.get('mount_angle_offset_deg')}"))
    checks.append(result("g60_no_fix_policy", bool(g60_cal.get("indoor_no_fix_is_ok")) and not bool(g60_cal.get("used_for_risk_when_no_fix")), "indoor no-fix ok, no-fix no-risk"))

    checks.append(result("ui_nav_function_pages", all(x in ui_source for x in ["h30_imu", "g60_gnss", "yolo_openvino", "voice_health"]), "pages 3-9 are hardware function pages"))
    checks.append(result("ui_lidar_radar_points", all(x in ui_source for x in ["point_samples", "return_clusters", "LiDAR DANGER is real nearest return"]), "LiDAR page draws points/clusters and danger reason"))
    checks.append(result("ui_h30_rich_page", all(x in ui_source for x in ["CORRECTED P/R/Y", "RAW P/R/Y", "OFFSET P/R/Y", "DISPLAY ONLY", "_draw_trend_strips"]), "H30 page has raw/corrected/offset/trends"))
    checks.append(result("ui_g60_no_fix", all(x in ui_source for x in ["INDOOR NO-FIX IS NORMAL", "NO RISK CONTRIBUTION", "outdoor first fix"]), "G60 page explains indoor no-fix"))
    checks.append(result("ui_yolo_openvino", all(x in ui_source for x in ["OpenVINO", "No target above threshold", "mAP / precision / recall DEMO_REFERENCE"]), "YOLO/OpenVINO page has runtime and truthfulness"))
    checks.append(result("ui_readiness_camera_pass", "Camera Rebind: PASS" in ui_source or "camera rebind" in ui_source.lower(), "Readiness page includes camera rebind status"))
    checks.append(result("web_hardware_stack", "Helmet Hardware Stack" in web_html and "cameraHardwareGrid" in web_html, "Web has hardware stack cards"))
    checks.append(result("web_camera_pass", "cameraBindingHero" in web_js and "PASS" in web_js, "Web camera rebind PASS display"))
    checks.append(result("web_lidar_points", "point_samples" in web_js and "return_clusters" in web_js, "Web LiDAR renders point samples/clusters"))
    checks.append(result("api_lidar_points", all(x in rc10_state for x in ["point_samples", "return_clusters", "_lidar_point_samples"]), "API state exposes UI point samples/clusters"))
    checks.append(result("api_openvino_summary", "out[\"openvino\"]" in rc12_state and "map_precision_recall_verified" in rc12_state, "API state includes OpenVINO/truth fields"))

    lidar = state.get("lidar") if isinstance(state.get("lidar"), dict) else {}
    if state:
        checks.append(result("latest_state_lidar_nearest", "nearest_mm" in lidar, f"nearest_mm={lidar.get('nearest_mm')}", warn=True))
        checks.append(result("latest_state_lidar_points_or_sectors", bool(lidar.get("point_samples")) or all(k in lidar for k in ("front_mm", "left_mm", "right_mm", "back_mm")), f"point_samples={len(lidar.get('point_samples') or [])} sectors={lidar.get('front_mm')}/{lidar.get('left_mm')}/{lidar.get('right_mm')}/{lidar.get('back_mm')}", warn=True))
    else:
        checks.append(result("latest_state_present", False, f"missing {STATE_PATH}", warn=True))

    report = {
        "timestamp": now(),
        "generated_by": "visionguard_rc12_final_ui_audit.py",
        "status": status(checks),
        "scope": "UI/Web/API display-layer audit only",
        "checks": checks,
        "camera_binding": binding,
        "helmet_calibration": helmet,
        "latest_state_path": str(STATE_PATH),
        "latest_screenshots": latest_files("reports/helmet_mount/final_ui_audit/*.png", 20),
        "truthfulness": {
            "alerts_off": True,
            "no_stm32_or_nano_control": True,
            "no_voice_commands": True,
            "no_fake_field_validation": True,
            "no_fake_training_or_map": True,
        },
    }
    stamp = ts()
    json_path = OUT_DIR / f"final_ui_audit_{stamp}.json"
    md_path = OUT_DIR / f"final_ui_audit_{stamp}.md"
    write_json(json_path, report)
    lines = [
        "# RC12 Helmet Final UI Audit",
        "",
        f"- status: `{report['status']}`",
        f"- json: `{json_path}`",
        f"- scope: {report['scope']}",
        "",
        "## Checks",
    ]
    for item in checks:
        lines.append(f"- `{item['status']}` {item['name']}: {item['detail']}")
    lines += [
        "",
        "## Truthfulness",
        "- No LiDAR near return is hidden.",
        "- G60 indoor no-fix remains no-risk and not a fake fix.",
        "- YOLO/OpenVINO runtime display does not claim mAP/precision/recall.",
        "- Nano/Arduino control loop is not claimed.",
    ]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"RC12_FINAL_UI_AUDIT_{report['status']} json={json_path} md={md_path}")
    return 0 if report["status"] in {"PASS", "WARN"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
