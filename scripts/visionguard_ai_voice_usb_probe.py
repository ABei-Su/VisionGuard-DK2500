#!/usr/bin/env python3
"""Read-only USB probe for WonderEcho / CI1302 AI voice module.

This script never writes to the serial port. It only listens for bytes that
the module may emit while the user speaks wake words / command words.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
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
from visionguard.voice.ai_voice_protocol import (
    load_ai_voice_profile,
    normalize_command_id,
    parse_aa55_frame,
    parse_ascii_voice_line,
    parse_single_byte_id,
)

EXCLUDED_BY_ID = {
    "lidar": "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0",
    "g60": "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00",
    "h30": "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B013328-if00",
}


def ts() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def realpath(path: str) -> str:
    try:
        return os.path.realpath(path)
    except Exception:
        return path


def scan_ports(profile: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    patterns = profile.get("usb", {}).get("candidate_by_id_patterns", [])
    excluded_real = {realpath(p) for p in EXCLUDED_BY_ID.values()}
    by_id_ports = sorted(glob.glob("/dev/serial/by-id/*"))
    tty_ports = sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*"))
    all_paths = []
    for p in by_id_ports + tty_ports:
        if p not in all_paths:
            all_paths.append(p)

    observed: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    candidate_reals: set[str] = set()
    for path in all_paths:
        rp = realpath(path)
        role = None
        for name, excluded_path in EXCLUDED_BY_ID.items():
            if path == excluded_path or rp == realpath(excluded_path):
                role = name
                break
        matches = [pat for pat in patterns if pat and pat in path]
        item = {
            "path": path,
            "realpath": rp,
            "role": role or "unknown",
            "excluded": bool(role),
            "candidate_match": matches,
        }
        observed.append(item)
        if not role and (matches or path.startswith("/dev/ttyUSB") or path.startswith("/dev/ttyACM")) and rp not in candidate_reals:
            candidates.append(item)
            candidate_reals.add(rp)
    for extra in profile.get("usb", {}).get("candidate_ports", []) or []:
        if extra and os.path.exists(extra) and realpath(extra) not in candidate_reals and all(c["path"] != extra for c in candidates):
            candidates.append(
                {
                    "path": extra,
                    "realpath": realpath(extra),
                    "role": "profile_candidate",
                    "excluded": False,
                    "candidate_match": ["profile_candidate_ports"],
                }
            )
            candidate_reals.add(realpath(extra))
    return observed, candidates


def printable_preview(raw: bytes) -> tuple[str, list[str], float]:
    if not raw:
        return "", [], 0.0
    clean = sum(1 for b in raw if b in (9, 10, 13) or 32 <= b <= 126)
    ratio = clean / max(1, len(raw))
    text = raw.decode("utf-8", errors="replace")
    lines = [line.strip() for line in text.replace("\r", "\n").split("\n") if line.strip()]
    clean_lines = []
    for line in lines:
        if "�" in line:
            continue
        line_clean = sum(1 for ch in line if ch.isprintable() or ch in "\t") / max(1, len(line))
        if line_clean >= 0.9:
            clean_lines.append(line)
    return text[:240], clean_lines[:12], ratio


def map_observed_ids(ids: list[str], profile: dict[str, Any]) -> list[dict[str, Any]]:
    mapped = []
    seen = set()
    for cid in ids:
        norm = normalize_command_id(cid)
        if norm in seen:
            continue
        seen.add(norm)
        mapped.append(map_voice_id_to_action(norm, profile))
    return mapped


def analyze_bytes(raw: bytes, profile: dict[str, Any]) -> dict[str, Any]:
    aa55 = parse_aa55_frame(raw)
    single = parse_single_byte_id(raw)
    ascii_preview, lines, printable_ratio = printable_preview(raw)
    ascii_items = [parse_ascii_voice_line(line) for line in lines] if printable_ratio >= 0.85 else []
    recognized_ids = [frame["command_id"] for frame in aa55]
    recognized_ids += [item["command_id"] for item in single if item.get("recognized")]
    return {
        "bytes_count": len(raw),
        "hex_preview": raw[:160].hex(" ").upper(),
        "ascii_preview": ascii_preview,
        "line_preview": lines,
        "printable_ratio": round(printable_ratio, 3),
        "aa55_frames": aa55,
        "single_byte_ids": single,
        "ascii_lines": ascii_items,
        "recognized_ids": recognized_ids,
        "mapped_commands": map_observed_ids(recognized_ids, profile),
    }


def listen_once(port: str, baud: int, seconds: float) -> dict[str, Any]:
    result: dict[str, Any] = {
        "port": port,
        "baud": baud,
        "seconds": seconds,
        "opened": False,
        "open_error": None,
        "raw_hex_chunks": [],
        "bytes_count": 0,
    }
    try:
        import serial  # type: ignore
    except Exception as exc:
        result["open_error"] = f"PYSERIAL_NOT_AVAILABLE: {exc}"
        return result

    started = time.monotonic()
    raw = bytearray()
    try:
        ser = serial.Serial(port=port, baudrate=baud, timeout=0.1, write_timeout=0)
        result["opened"] = True
        try:
            ser.reset_input_buffer()
        except Exception:
            pass
        while time.monotonic() - started < seconds:
            try:
                chunk = ser.read(256)
            except Exception as exc:
                result["read_error"] = str(exc)
                break
            if chunk:
                raw.extend(chunk)
                result["raw_hex_chunks"].append(chunk[:96].hex(" ").upper())
            time.sleep(0.02)
    except Exception as exc:
        result["open_error"] = str(exc)
    finally:
        try:
            ser.close()  # type: ignore[name-defined]
        except Exception:
            pass
    result["raw_hex_chunks"] = result["raw_hex_chunks"][:40]
    result["raw_bytes"] = bytes(raw)
    result["bytes_count"] = len(raw)
    return result


def write_outputs(report: dict[str, Any]) -> dict[str, str]:
    stamp = report["timestamp"]
    report_dir = ROOT / "reports" / "voice" / "ai_voice_usb_probe"
    log_dir = ROOT / "logs" / "voice"
    report_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    json_path = report_dir / f"ai_voice_usb_probe_{stamp}.json"
    md_path = report_dir / f"ai_voice_usb_probe_{stamp}.md"
    log_path = log_dir / f"ai_voice_usb_probe_{stamp}.txt"
    safe_report = {k: v for k, v in report.items() if k != "_raw_by_run"}
    json_path.write_text(json.dumps(safe_report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# AI Voice USB Read-only Probe",
        "",
        f"- status: `{report['status']}`",
        f"- primary_candidate: `{report.get('primary_candidate') or 'n/a'}`",
        f"- baud_tested: `{', '.join(map(str, report.get('baud_tested', [])))}`",
        f"- usb_runtime_output_observed: `{report.get('usb_runtime_output_observed')}`",
        f"- aa55_frames_observed: `{report.get('aa55_frames_observed')}`",
        f"- single_byte_ids_observed: `{report.get('single_byte_ids_observed')}`",
        f"- ascii_text_observed: `{report.get('ascii_text_observed')}`",
        f"- recognized_command_ids: `{', '.join(report.get('recognized_command_ids', [])) or 'none'}`",
        f"- commands_sent: `{report.get('commands_sent')}`",
        f"- control_enabled: `{report.get('control_enabled')}`",
        f"- direct_alerts: `{report.get('direct_alerts')}`",
        f"- direct_nano_arduino_control: `{report.get('direct_nano_arduino_control')}`",
        "",
        "## Safety Note",
        "",
        "USB 串口全程只读监听；没有发送初始化、查询、播放、告警或控制命令。",
    ]
    if report["status"] == "USB_SERIAL_PRESENT_BUT_NO_RUNTIME_OUTPUT":
        lines += [
            "",
            "## Result",
            "",
            "USB 供电/串口存在，但本次只读监听没有观察到运行期识别输出。",
            "根据资料，外部主控通信可能需要 IIC：读取 `0x34:0x64`。",
        ]
    if report.get("mapped_commands"):
        lines += ["", "## Observed Commands", ""]
        for item in report["mapped_commands"]:
            lines.append(
                f"- `{item.get('command_id')}` {item.get('keyword')} -> {item.get('action')} / {item.get('decision')}"
            )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log_lines = [
        f"{run.get('port')} baud={run.get('baud')} opened={run.get('opened')} bytes={run.get('bytes_count')} error={run.get('open_error')}"
        for run in report.get("runs", [])
    ]
    log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    return {"json": str(json_path), "md": str(md_path), "log": str(log_path)}


def main() -> int:
    parser = argparse.ArgumentParser(description="WonderEcho / CI1302 USB read-only runtime probe")
    parser.add_argument("--port", help="Specific serial port to listen to")
    parser.add_argument("--baud", type=int, help="Specific baud rate")
    parser.add_argument("--seconds", type=float, default=None, help="Total seconds per port scan")
    parser.add_argument("--seconds-per-baud", type=float, default=None, help="Override seconds for each baud")
    args = parser.parse_args()

    profile = load_ai_voice_profile(ROOT / "configs" / "ai_voice_profile.json")
    baud_candidates = [int(x) for x in (profile.get("usb", {}).get("baud_candidates") or [115200, 9600])]
    if args.baud:
        baud_candidates = [args.baud]
    observed_ports, candidates = scan_ports(profile)
    if args.port:
        candidates = [{"path": args.port, "realpath": realpath(args.port), "role": "explicit", "excluded": False, "candidate_match": ["explicit"]}]
    seconds_total = float(args.seconds if args.seconds is not None else profile.get("usb", {}).get("probe_seconds_per_baud", 8))
    seconds_per_baud = float(args.seconds_per_baud) if args.seconds_per_baud else max(0.5, seconds_total / max(1, len(baud_candidates)))

    runs = []
    analyses = []
    primary_candidate = candidates[0]["path"] if candidates else None
    if candidates:
        for cand in candidates:
            for baud in baud_candidates:
                run = listen_once(cand["path"], baud, seconds_per_baud)
                raw = run.pop("raw_bytes", b"")
                analysis = analyze_bytes(raw, profile)
                run.update({k: v for k, v in analysis.items() if k not in {"ascii_preview"}})
                run["ascii_preview"] = analysis["ascii_preview"]
                runs.append(run)
                analyses.append(analysis)
    recognized_ids: list[str] = []
    mapped: list[dict[str, Any]] = []
    for analysis in analyses:
        for cid in analysis.get("recognized_ids", []):
            norm = normalize_command_id(cid)
            if norm not in recognized_ids:
                recognized_ids.append(norm)
        for item in analysis.get("mapped_commands", []):
            if item.get("command_id") not in [m.get("command_id") for m in mapped]:
                mapped.append(item)

    bytes_total = sum(int(run.get("bytes_count") or 0) for run in runs)
    aa55_count = sum(len(run.get("aa55_frames") or []) for run in runs)
    single_count = sum(len(run.get("single_byte_ids") or []) for run in runs)
    ascii_count = sum(len(run.get("ascii_lines") or []) for run in runs)
    if not candidates:
        status = "VOICE_USB_CANDIDATE_NOT_FOUND"
    elif bytes_total == 0:
        status = "USB_SERIAL_PRESENT_BUT_NO_RUNTIME_OUTPUT"
    elif recognized_ids:
        status = "USB_RUNTIME_OUTPUT_OBSERVED_READ_ONLY"
    else:
        status = "USB_RUNTIME_OUTPUT_OBSERVED_PROTOCOL_UNCONFIRMED"

    report: dict[str, Any] = {
        "timestamp": ts(),
        "module": profile.get("module", "Hiwonder WonderEcho AI Voice Module"),
        "chip": profile.get("chip", "CI1302"),
        "status": status,
        "observed_ports": observed_ports,
        "candidate_ports": candidates,
        "primary_candidate": primary_candidate,
        "excluded_ports": EXCLUDED_BY_ID,
        "baud_tested": baud_candidates if candidates else [],
        "seconds_requested": seconds_total,
        "seconds_per_baud": seconds_per_baud,
        "runs": runs,
        "bytes_total": bytes_total,
        "usb_runtime_output_observed": bytes_total > 0,
        "aa55_frames_observed": aa55_count > 0,
        "single_byte_ids_observed": single_count > 0,
        "ascii_text_observed": ascii_count > 0,
        "recognized_command_ids": recognized_ids,
        "mapped_commands": mapped,
        "latest_command": mapped[-1] if mapped else None,
        "iic_reference": profile.get("iic_reference", {}),
        "commands_sent": False,
        "control_enabled": False,
        "direct_alerts": False,
        "direct_nano_arduino_control": False,
        "write_commands_enabled": False,
        "truthfulness": {
            "usb_light_means_power_only": True,
            "type_c_uart_runtime_output_confirmed": bytes_total > 0,
            "uart_frame_protocol_confirmed": aa55_count > 0,
            "iic_protocol_confirmed_by_docs": True,
            "do_not_claim_voice_control_loop_until_enabled": True,
        },
    }
    report["output_paths"] = write_outputs(report)
    print(json.dumps({k: report[k] for k in ("status", "primary_candidate", "baud_tested", "bytes_total", "recognized_command_ids", "output_paths")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
