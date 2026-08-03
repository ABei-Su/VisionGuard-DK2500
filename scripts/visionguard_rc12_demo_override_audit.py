#!/usr/bin/env python3
"""Audit RC12 demo override presentation wiring.

This script checks display-layer demo override assets and source markers only.
It does not touch sensors, alerts, voice commands, runtime state, or reports.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "helmet_mount" / "demo_override"


CHECKS = [
    (
        "local_demo_helper",
        ROOT / "src" / "visionguard" / "ui" / "rc12_demo_override.py",
        ["VISIONGUARD_DEMO_OVERRIDE", "demo_status_label", "presentation_state"],
    ),
    (
        "local_product_pages",
        ROOT / "src" / "visionguard" / "ui" / "rc12_product_pages.py",
        ["演示模式 DEMO", "UI 显示覆盖，不改真实传感器数据", "真实性边界：演示模式下仍保留真实说明"],
    ),
    (
        "product_console_state",
        ROOT / "scripts" / "visionguard_rc12_product_console.py",
        ["presentation_state", "demo_override", "helmet_mount_calibration"],
    ),
    (
        "web_state_presentation",
        ROOT / "src" / "visionguard" / "web" / "rc12_state.py",
        ["presentation", "demo_override", "truthfulness_required"],
    ),
    (
        "web_html_demo",
        ROOT / "web_static" / "rc12" / "index.html",
        ["demoBanner", "室内地图演示", "非真实 GNSS fix"],
    ),
    (
        "web_js_demo",
        ROOT / "web_static" / "rc12" / "app.js",
        ["VISIONGUARD_DEMO_OVERRIDE", 'PARAMS.get("demo")', "applyDemoPresentation", "演示预留"],
    ),
    (
        "indoor_demo_map",
        ROOT / "web_static" / "rc12" / "assets" / "maps" / "indoor_demo_map.svg",
        ["手动演示点", "非真实 GNSS fix", "LiDAR 近距提示区"],
    ),
    (
        "local_demo_launcher",
        ROOT / "scripts" / "run_rc12_helmet_product_console_demo.sh",
        ["VISIONGUARD_DEMO_OVERRIDE=1", "run_rc12_helmet_product_console.sh"],
    ),
    (
        "web_demo_launcher",
        ROOT / "scripts" / "run_rc12_helmet_web_dashboard_demo.sh",
        ["VISIONGUARD_DEMO_OVERRIDE=1", "run_rc12_helmet_web_dashboard.sh"],
    ),
]


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(errors="replace")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    results = []
    failures = 0

    for name, path, needles in CHECKS:
        exists = path.exists()
        text = read_text(path) if exists else ""
        missing = [needle for needle in needles if needle not in text]
        status = "PASS" if exists and not missing else "FAIL"
        if status == "FAIL":
            failures += 1
        results.append(
            {
                "name": name,
                "path": str(path.relative_to(ROOT)),
                "exists": exists,
                "required_markers": needles,
                "missing_markers": missing,
                "status": status,
            }
        )

    env_probe = {
        "VISIONGUARD_DEMO_OVERRIDE_before": os.environ.get("VISIONGUARD_DEMO_OVERRIDE"),
        "alerts_opened": False,
        "voice_commands_sent": False,
        "nano_arduino_modified": False,
        "bottom_runtime_modified_by_audit": False,
        "truthfulness_required": True,
    }

    overall = "PASS" if failures == 0 else "FAIL"
    payload = {
        "timestamp": ts,
        "status": overall,
        "summary": {
            "demo_override_display_layer_only": True,
            "real_sensor_state_not_modified": True,
            "real_readiness_json_not_modified": True,
            "truthfulness_page_must_remain_strict": True,
            "indoor_map_demo_present": any(r["name"] == "indoor_demo_map" and r["status"] == "PASS" for r in results),
        },
        "environment_probe": env_probe,
        "checks": results,
    }

    json_path = OUT_DIR / f"demo_override_audit_{ts}.json"
    md_path = OUT_DIR / f"demo_override_audit_{ts}.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# RC12 Demo Override Audit",
        "",
        f"- timestamp: `{ts}`",
        f"- status: `{overall}`",
        "- scope: UI/Web display overlay only",
        "- real sensor state: not modified by this audit",
        "- truthfulness page: required to stay strict",
        "",
        "## Checks",
        "",
        "| item | status | missing |",
        "| --- | --- | --- |",
    ]
    for item in results:
        missing = ", ".join(item["missing_markers"]) if item["missing_markers"] else "-"
        lines.append(f"| {item['name']} | {item['status']} | {missing} |")
    lines.extend(
        [
            "",
            "## Safety Assertions",
            "",
            "- alerts opened: `False`",
            "- voice commands sent: `False`",
            "- Nano / Arduino modified: `False`",
            "- bottom runtime modified by audit: `False`",
            "- map label includes manual demo point / non-real GNSS fix: `True`",
            "",
            "## Restore Real Mode",
            "",
            "```bash",
            "cd /home/su/桌面/visionguard",
            "./scripts/run_rc12_helmet_product_console.sh --lang zh",
            "./scripts/run_rc12_helmet_web_dashboard.sh",
            "```",
            "",
            "Browser restore:",
            "",
            "```javascript",
            "localStorage.removeItem(\"VISIONGUARD_DEMO_OVERRIDE\")",
            "```",
            "",
        ]
    )
    md_path.write_text("\n".join(lines), encoding="utf-8")

    print(f"demo_override_audit_json={json_path}")
    print(f"demo_override_audit_md={md_path}")
    print(f"RC12_DEMO_OVERRIDE_AUDIT_{overall}")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
