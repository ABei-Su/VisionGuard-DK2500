#!/usr/bin/env python3
"""Helmet-mounted VisionGuard preflight check.

Read-only checks only: no alerts, no Arduino/Nano control, no voice commands,
and no sensor configuration writes.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from helmet_mount_common import (
    CAMERA_MAP,
    CONFIG_PATH,
    G60_PORT,
    H30_PORT,
    LIDAR_PORT,
    LOG_DIR,
    REPORT_DIR,
    ROOT,
    VOICE_PORT,
    ensure_config,
    hostname,
    import_ok,
    iso_now,
    path_check,
    realpath_text,
    status_from_checks,
    ts,
    write_json,
    write_log,
    write_md,
)


def main() -> int:
    parse_args()
    ensure_config()
    stamp = ts()
    checks: list[dict[str, object]] = []
    checks.append({"name": "project_root", "expected": str(ROOT), "actual": str(Path.cwd()), "status": "PASS" if Path.cwd() == ROOT else "WARN"})
    checks.append({"name": "python_venv", **path_check(ROOT / ".venv" / "bin" / "python", required=True)})
    for rel in (
        "scripts/run_rc12_full_showcase.sh",
        "scripts/run_rc12_web_dashboard.sh",
        "scripts/run_rc12_product_console.sh",
        "scripts/visionguard_rc12_web_dashboard.py",
        "scripts/visionguard_rc12_product_console.py",
        "scripts/visionguard_rc12_visual_showcase.py",
        "reports/rc12",
        "src/visionguard/runtime/rc8_async_pipeline.py",
    ):
        item = path_check(ROOT / rel, required=True)
        item["name"] = rel
        checks.append(item)
    for role, device in CAMERA_MAP.items():
        item = path_check(device, required=True)
        item.update({"name": f"camera_{role}", "device": device})
        checks.append(item)
    for name, port, required in (
        ("lidar_by_id", LIDAR_PORT, True),
        ("h30_by_id", H30_PORT, True),
        ("g60_by_id", G60_PORT, True),
        ("voice_by_id_read_only_candidate", VOICE_PORT, False),
    ):
        item = path_check(port, required=required)
        item.update({"name": name, "port": port, "realpath": realpath_text(port)})
        if name.startswith("voice") and not item["exists"]:
            item["status"] = "WARN"
            item["note"] = "AI voice USB candidate not present now; read-only only when present."
        checks.append(item)
    serial_ok, serial_err = import_ok("serial")
    checks.append({"name": "pyserial_import", "status": "PASS" if serial_ok else "FAIL", "error": serial_err})
    openvino = openvino_check()
    checks.append(openvino)
    for module in (
        "visionguard.runtime.rc8_async_pipeline",
        "visionguard.web.rc12_server",
        "visionguard.web.rc12_state",
        "visionguard.ui.rc12_product_pages",
    ):
        ok, err = import_ok(module)
        checks.append({"name": f"import_{module}", "status": "PASS" if ok else "FAIL", "error": err})
    status = status_from_checks(checks)
    data = {
        "generated_by": "visionguard_helmet_mount_preflight.py",
        "timestamp": iso_now(),
        "hostname": hostname(),
        "project_root": str(ROOT),
        "config_path": str(CONFIG_PATH),
        "status": status,
        "checks": checks,
        "safety": {
            "alerts_enabled": False,
            "arduino_nano_control": False,
            "voice_commands_sent": False,
            "stm32_control": False,
        },
    }
    json_path = REPORT_DIR / f"preflight_{stamp}.json"
    md_path = REPORT_DIR / f"preflight_{stamp}.md"
    log_path = LOG_DIR / f"preflight_{stamp}.txt"
    write_json(json_path, data)
    write_md(md_path, "VisionGuard Helmet Mount Preflight", data, preflight_notes())
    write_log(log_path, data)
    print(f"HELMET_PREFLIGHT_{status}")
    print(f"json={json_path}")
    print(f"md={md_path}")
    print(f"log={log_path}")
    return 0 if status in {"PASS", "WARN"} else 2


def openvino_check() -> dict[str, object]:
    try:
        from openvino import Core  # type: ignore

        devices = list(Core().available_devices)
        return {"name": "openvino_devices", "status": "PASS" if devices else "WARN", "available_devices": devices}
    except Exception as exc:
        return {"name": "openvino_devices", "status": "WARN", "available_devices": [], "error": f"{type(exc).__name__}: {exc}"}


def preflight_notes() -> list[str]:
    return [
        "",
        "## Safety Boundary",
        "",
        "- This check does not open alerts.",
        "- This check does not control Arduino, Nano, or STM32 hardware.",
        "- This check does not send any bytes to the AI voice module.",
        "- Serial devices are checked by by-id path, not by ttyUSB/ttyACM numbering.",
    ]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Helmet-mounted VisionGuard preflight check")
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(main())
