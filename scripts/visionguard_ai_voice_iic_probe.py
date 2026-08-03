#!/usr/bin/env python3
"""Read-only IIC/I2C probe for WonderEcho / CI1302 result register."""

from __future__ import annotations

import argparse
import glob
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from visionguard.voice.ai_voice_mapper import map_voice_id_to_action
from visionguard.voice.ai_voice_protocol import decode_result_id, load_ai_voice_profile


def stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def import_smbus() -> tuple[Any | None, str | None]:
    try:
        import smbus2  # type: ignore

        return smbus2.SMBus, "smbus2"
    except Exception:
        pass
    try:
        import smbus  # type: ignore

        return smbus.SMBus, "smbus"
    except Exception as exc:
        return None, str(exc)


def write_report(report: dict[str, Any]) -> dict[str, str]:
    out_dir = ROOT / "reports" / "voice" / "ai_voice_iic_probe"
    log_dir = ROOT / "logs" / "voice"
    out_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    base = f"ai_voice_iic_probe_{report['timestamp']}"
    json_path = out_dir / f"{base}.json"
    md_path = out_dir / f"{base}.md"
    log_path = log_dir / f"{base}.txt"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# AI Voice IIC Read-only Probe",
        "",
        f"- status: `{report['status']}`",
        f"- buses: `{', '.join(report.get('buses', [])) or 'none'}`",
        f"- smbus_provider: `{report.get('smbus_provider') or 'n/a'}`",
        f"- address: `{report.get('address_hex')}`",
        f"- result_register: `{report.get('result_register_hex')}`",
        f"- commands_sent: `{report.get('commands_sent')}`",
        f"- writes_performed: `{report.get('writes_performed')}`",
        "",
        "只读取识别结果寄存器，不写播放寄存器 `0x6E`，不写地址寄存器 `0x03`。",
    ]
    if report.get("mapped_commands"):
        lines += ["", "## Read IDs", ""]
        for item in report["mapped_commands"]:
            lines.append(f"- `{item.get('command_id')}` {item.get('keyword')} -> {item.get('decision')}")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log_path.write_text(json.dumps({"status": report["status"], "errors": report.get("errors", [])}, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"json": str(json_path), "md": str(md_path), "log": str(log_path)}


def main() -> int:
    parser = argparse.ArgumentParser(description="WonderEcho / CI1302 IIC read-only probe")
    parser.add_argument("--seconds", type=float, default=10)
    parser.add_argument("--bus", type=int, default=None)
    parser.add_argument("--addr", default=None)
    args = parser.parse_args()

    profile = load_ai_voice_profile(ROOT / "configs" / "ai_voice_profile.json")
    ref = profile.get("iic_reference", {})
    address = int(str(args.addr or ref.get("default_addr", "0x34")), 16)
    register = int(str(ref.get("result_register", "0x64")), 16)
    buses = sorted(glob.glob("/dev/i2c-*"))
    report: dict[str, Any] = {
        "timestamp": stamp(),
        "module": profile.get("module", "Hiwonder WonderEcho AI Voice Module"),
        "chip": profile.get("chip", "CI1302"),
        "buses": buses,
        "bus_requested": args.bus,
        "address_hex": f"0x{address:02X}",
        "result_register_hex": f"0x{register:02X}",
        "speak_register_not_written": ref.get("speak_register", "0x6E"),
        "address_change_register_not_written": ref.get("address_change_register", "0x03"),
        "samples": [],
        "mapped_commands": [],
        "commands_sent": False,
        "control_enabled": False,
        "writes_performed": False,
        "direct_alerts": False,
        "direct_nano_arduino_control": False,
        "errors": [],
    }
    if not buses:
        report["status"] = "IIC_BUS_NOT_FOUND"
        report["output_paths"] = write_report(report)
        print(json.dumps({"status": report["status"], "output_paths": report["output_paths"]}, ensure_ascii=False, indent=2))
        return 0

    SMBus, provider = import_smbus()
    report["smbus_provider"] = provider if SMBus else None
    if SMBus is None:
        report["status"] = "SMBUS_NOT_AVAILABLE"
        report["errors"].append(str(provider))
        report["output_paths"] = write_report(report)
        print(json.dumps({"status": report["status"], "output_paths": report["output_paths"]}, ensure_ascii=False, indent=2))
        return 0

    bus_nums = [args.bus] if args.bus is not None else [int(Path(p).name.split("-")[-1]) for p in buses]
    deadline = time.monotonic() + max(0.5, args.seconds)
    seen_ids: set[str] = set()
    read_ok = False
    while time.monotonic() < deadline:
        for bus_num in bus_nums:
            try:
                with SMBus(bus_num) as bus:
                    value = int(bus.read_byte_data(address, register)) & 0xFF
                read_ok = True
                decoded = decode_result_id(value)
                sample = {
                    "bus": bus_num,
                    "value": value,
                    "value_hex": f"0x{value:02X}",
                    "decoded": decoded,
                }
                report["samples"].append(sample)
                if decoded.get("recognized") and decoded["command_id"] not in seen_ids:
                    seen_ids.add(decoded["command_id"])
                    report["mapped_commands"].append(map_voice_id_to_action(decoded["command_id"], profile))
            except Exception as exc:
                report["errors"].append(f"bus {bus_num}: {exc}")
        time.sleep(1.0)

    report["status"] = "READ_OK" if read_ok else "READ_FAIL"
    report["output_paths"] = write_report(report)
    print(json.dumps({"status": report["status"], "samples": len(report["samples"]), "output_paths": report["output_paths"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
