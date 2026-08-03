"""Read-only RC12 device occupancy and hardware-output probe helpers.

This module never opens sensors for capture and never writes hardware outputs.
It is used by UI/Web launchers to avoid multiple live owners fighting over the
same cameras, LiDAR, or GNSS serial devices.
"""

from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List

ROOT = Path(__file__).resolve().parents[3]
EXPECTED_CAMERAS = {
    "front_main": "/dev/video4",
    "rear_left": "/dev/video0",
    "rear_right": "/dev/video2",
}
EXPECTED_SERIALS = {
    "lidar": "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0",
    "h30": "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00",
    "g60": "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00",
    "voice_candidate": "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0",
}
LIVE_OWNER_PATHS = [
    EXPECTED_CAMERAS["front_main"],
    EXPECTED_CAMERAS["rear_left"],
    EXPECTED_CAMERAS["rear_right"],
    EXPECTED_SERIALS["lidar"],
    EXPECTED_SERIALS["g60"],
]


def run_command(args: List[str], timeout: float = 3.0) -> Dict[str, Any]:
    try:
        proc = subprocess.run(args, cwd=str(ROOT), text=True, capture_output=True, timeout=timeout, check=False)
        return {"cmd": args, "returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}
    except Exception as exc:  # noqa: BLE001 - diagnostic helper must not crash UI
        return {"cmd": args, "returncode": -1, "stdout": "", "stderr": str(exc)}


def path_status(paths: Dict[str, str]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for name, raw in paths.items():
        p = Path(raw)
        exists = p.exists()
        try:
            target = str(p.resolve()) if exists else ""
        except Exception:
            target = ""
        out[name] = {"path": raw, "exists": exists, "target": target}
    return out


def parse_lsof(text: str) -> List[Dict[str, Any]]:
    lines = [line for line in str(text or "").splitlines() if line.strip()]
    if len(lines) <= 1:
        return []
    rows: List[Dict[str, Any]] = []
    for line in lines[1:]:
        parts = line.split()
        if len(parts) < 9:
            continue
        rows.append({
            "command": parts[0],
            "pid": _int(parts[1]),
            "user": parts[2],
            "fd": parts[3],
            "type": parts[4],
            "device": parts[5],
            "size_off": parts[6],
            "node": parts[7],
            "name": " ".join(parts[8:]),
        })
    return rows


def lsof_for(paths: Iterable[str]) -> Dict[str, Any]:
    existing = [p for p in paths if Path(p).exists()]
    if not existing:
        return {"entries": [], "raw": "", "paths_checked": list(paths)}
    result = run_command(["lsof", *existing], timeout=4.0)
    return {"entries": parse_lsof(result.get("stdout", "")), "raw": result, "paths_checked": existing}


def visionguard_processes() -> List[str]:
    result = run_command(["ps", "-ef"], timeout=4.0)
    lines = []
    for line in result.get("stdout", "").splitlines():
        if "visionguard" in line and "grep" not in line:
            lines.append(line)
    return lines


def live_device_busy(exclude_pid: int | None = None) -> Dict[str, Any]:
    exclude = int(exclude_pid or os.getpid())
    lsof = lsof_for(LIVE_OWNER_PATHS)
    owners = []
    for row in lsof.get("entries", []):
        pid = _int(row.get("pid"))
        if pid and pid != exclude:
            owners.append(row)
    return {
        "busy": bool(owners),
        "owners": owners,
        "paths": LIVE_OWNER_PATHS,
        "exclude_pid": exclude,
    }


def hardware_alert_probe(config_path: str | Path = ROOT / "configs" / "alerts_profile.json") -> Dict[str, Any]:
    cfg = _read_json(Path(config_path)) or {}
    alerts = cfg.get("alerts", {}) if isinstance(cfg.get("alerts"), dict) else {}
    configured = alerts.get("hardware_device_path") or alerts.get("device_path")
    configured_exists = bool(configured and Path(str(configured)).exists())
    led_paths = sorted(str(p) for p in Path("/sys/class/leds").glob("*") if p.exists()) if Path("/sys/class/leds").exists() else []
    gpiochips = sorted(str(p) for p in Path("/dev").glob("gpiochip*"))
    return {
        "software_alerts_enabled": bool(alerts.get("software_output", True)),
        "hardware_output_requested": bool(alerts.get("hardware_output", False)),
        "requires_manual_arm": bool(alerts.get("requires_manual_arm", True)),
        "configured_hardware_device_path": configured,
        "configured_hardware_device_exists": configured_exists,
        "confirmed_output_device": configured_exists,
        "candidate_led_paths": led_paths,
        "candidate_gpiochips": gpiochips,
        "nano_arduino_controlled_by_dk2500": False,
        "voice_commands_sent": False,
        "note": "硬件输出只有配置路径存在且 --arm-alerts 时才会尝试；候选 LED/GPIO 不等于已确认输出设备。",
    }


def probe_devices(include_lsof: bool = True) -> Dict[str, Any]:
    video_nodes = sorted(str(p) for p in Path("/dev").glob("video*"))
    serial_by_id = path_status(EXPECTED_SERIALS)
    cameras = path_status(EXPECTED_CAMERAS)
    out: Dict[str, Any] = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "expected_cameras": cameras,
        "expected_serials": serial_by_id,
        "video_nodes": video_nodes,
        "serial_by_id_listing": run_command(["ls", "-l", "/dev/serial/by-id"], timeout=4.0),
        "v4l2_devices": run_command(["v4l2-ctl", "--list-devices"], timeout=5.0),
        "visionguard_processes": visionguard_processes(),
        "hardware_alert_probe": hardware_alert_probe(),
    }
    if include_lsof:
        out["lsof_live_paths"] = lsof_for(LIVE_OWNER_PATHS)
        out["live_device_busy"] = live_device_busy()
    return out


def write_probe_report(data: Dict[str, Any], report_dir: str | Path = ROOT / "reports" / "device_probe") -> Dict[str, str]:
    dest = Path(report_dir)
    dest.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = dest / f"rc12_device_probe_{stamp}.json"
    md_path = dest / f"rc12_device_probe_{stamp}.md"
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(_probe_md(data), encoding="utf-8")
    return {"json": str(json_path), "md": str(md_path)}


def _probe_md(data: Dict[str, Any]) -> str:
    busy = data.get("live_device_busy", {})
    alerts = data.get("hardware_alert_probe", {})
    lines = [
        "# VisionGuard RC12 Device Probe",
        "",
        f"- 时间: {data.get('timestamp')}",
        f"- live 设备被其他进程占用: {bool(busy.get('busy'))}",
        f"- 占用进程数量: {len(busy.get('owners') or [])}",
        f"- 软件告警可用: {alerts.get('software_alerts_enabled')}",
        f"- 硬件输出已确认: {alerts.get('confirmed_output_device')}",
        f"- 硬件输出配置路径: {alerts.get('configured_hardware_device_path') or '未配置'}",
        "",
        "## 摄像头绑定",
    ]
    for name, item in (data.get("expected_cameras") or {}).items():
        lines.append(f"- {name}: {item.get('path')} exists={item.get('exists')} target={item.get('target')}")
    lines.extend(["", "## 串口 by-id"])
    for name, item in (data.get("expected_serials") or {}).items():
        lines.append(f"- {name}: {item.get('path')} exists={item.get('exists')} target={item.get('target')}")
    lines.extend(["", "## live 占用"])
    owners = busy.get("owners") or []
    if not owners:
        lines.append("- 未发现其他进程占用 live 设备。")
    for row in owners:
        lines.append(f"- pid={row.get('pid')} command={row.get('command')} fd={row.get('fd')} name={row.get('name')}")
    lines.extend(["", "## 说明", "- 本报告只读探测，不打开采集、不写串口、不触发硬件告警。"])
    return "\n".join(lines) + "\n"


def _read_json(path: Path) -> Dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    except Exception:
        return None


def _int(value: Any) -> int | None:
    try:
        return int(value)
    except Exception:
        return None
