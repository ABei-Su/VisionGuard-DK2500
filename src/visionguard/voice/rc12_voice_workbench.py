"""RC12 voice USB read-only workbench.

Read-only only: this module never writes bytes to the voice module and never
enables control or alert output.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List

from visionguard.voice.rc11_voice_probe import BAUDS, DEFAULT_VOICE_BY_ID, probe_voice_readonly

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "reports" / "rc12"
LOGS = ROOT / "logs" / "rc12"
HISTORY = REPORTS / "voice_workbench_history.json"


def run_workbench(port: str = DEFAULT_VOICE_BY_ID, seconds: float = 5.0, read_only: bool = True, root: Path | str = ROOT) -> Dict[str, Any]:
    if not read_only:
        raise ValueError("RC12 voice workbench is read-only only")
    root = Path(root)
    ts = time.strftime("%Y%m%d_%H%M%S")
    raw_log = root / "logs" / "rc12" / f"voice_workbench_raw_{ts}.txt"
    result = probe_voice_readonly(port=port, seconds=seconds, bauds=BAUDS, raw_log=raw_log).to_dict()
    result.update(
        {
            "by_id_path": port,
            "read_only": True,
            "commands_sent": False,
            "control_enabled": False,
            "alert_output_enabled": False,
            "protocol_confirmed": False,
            "integration_mode": "READ_ONLY_PROBE",
            "next_required_action": "Need protocol document or known frame format before any control integration.",
            "raw_log": str(raw_log),
        }
    )
    history = load_history(root)
    history.append(
        {
            "timestamp": time.time(),
            "candidate_present": bool(result.get("candidate_present")),
            "readable_baud": list(result.get("readable_baud") or []),
            "status": result.get("status"),
        }
    )
    history = history[-25:]
    save_history(history, root)
    readable_history = sorted({int(b) for item in history for b in item.get("readable_baud", [])})
    seen = any(item.get("candidate_present") for item in history)
    last_seen = next((item.get("timestamp") for item in reversed(history) if item.get("candidate_present")), None)
    summary = {
        "current_candidate_present": bool(result.get("candidate_present")),
        "candidate_present": bool(result.get("candidate_present")),
        "ever_seen_candidate": bool(seen),
        "last_seen_time": last_seen,
        "by_id_path": port,
        "candidate_port": port,
        "readable_baud_history": readable_history,
        "current_readable_baud": list(result.get("readable_baud") or []),
        "readable_baud": list(result.get("readable_baud") or []),
        "protocol_confirmed": False,
        "read_only": True,
        "commands_sent": False,
        "control_enabled": False,
        "alert_output_enabled": False,
        "status": status(result, seen),
        "ascii_preview": result.get("ascii_preview", {}),
        "hex_preview": result.get("hex_preview", {}),
        "bytes_count": result.get("bytes_count", {}),
        "lines_count": result.get("lines_count", {}),
        "possible_frame_headers": result.get("possible_frame_headers", {}),
        "stable_output_detected": bool(result.get("stable_output_detected")),
        "history_count": len(history),
        "raw_log": str(raw_log),
        "next_required_action": "Confirm protocol documentation/known frames before enabling any command path.",
    }
    return summary


def status(result: Dict[str, Any], ever_seen: bool) -> str:
    if result.get("candidate_present"):
        return "USB_READABLE_PROTOCOL_UNCONFIRMED" if result.get("readable_baud") else "USB_PRESENT_PROTOCOL_UNKNOWN"
    if ever_seen:
        return "USB_MODULE_NOT_PRESENT_NOW_PREVIOUSLY_SEEN"
    return "USB_CANDIDATE_NOT_FOUND"


def load_history(root: Path | str = ROOT) -> List[Dict[str, Any]]:
    path = Path(root) / "reports" / "rc12" / "voice_workbench_history.json"
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
    except Exception:
        return []
    return []


def save_history(history: List[Dict[str, Any]], root: Path | str = ROOT) -> None:
    path = Path(root) / "reports" / "rc12" / "voice_workbench_history.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")


def write_workbench(data: Dict[str, Any], out_json: Path, out_md: Path) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# RC12 Voice Workbench",
        "",
        f"- Current candidate present: {data['current_candidate_present']}",
        f"- Ever seen candidate: {data['ever_seen_candidate']}",
        f"- By-id path: `{data['by_id_path']}`",
        f"- Current readable baud: {data['current_readable_baud']}",
        f"- Readable baud history: {data['readable_baud_history']}",
        f"- Protocol confirmed: {data['protocol_confirmed']}",
        f"- Read only: {data['read_only']}",
        f"- Commands sent: {data['commands_sent']}",
        f"- Control enabled: {data['control_enabled']}",
        f"- Alert output enabled: {data['alert_output_enabled']}",
        "",
        "USB presence/readability is not protocol confirmation. RC12 sends no bytes.",
    ]
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

