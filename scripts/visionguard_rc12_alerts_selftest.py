#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from visionguard.alerts.rc12_alert_manager import RC12AlertManager


def main() -> int:
    ap = argparse.ArgumentParser(description="RC12 Intel-side alerts selftest")
    ap.add_argument("--software-only", action="store_true")
    ap.add_argument("--arm-alerts", action="store_true")
    ap.add_argument("--duration", type=float, default=3.0)
    ap.add_argument("--config", default="configs/alerts_profile.json")
    args = ap.parse_args()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    rdir = ROOT / "reports" / "alerts"
    ldir = ROOT / "logs" / "alerts"
    rdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)

    mgr = RC12AlertManager(config_path=ROOT / args.config, armed=bool(args.arm_alerts and not args.software_only))
    if args.software_only:
        mgr.hardware_output = False

    events = []
    for level in ["WARNING", "DANGER"]:
        ev = mgr.handle_risk(level, reason="alerts_selftest")
        if ev:
            events.append(ev)
        time.sleep(min(max(args.duration / 2, 0.2), mgr.rate_limit_sec + 0.1))
    mgr.close()

    status = "PASS" if (events or not mgr.enabled) else "WARN"
    payload = {
        "timestamp": ts,
        "status": status,
        "software_only": args.software_only,
        "arm_alerts": args.arm_alerts,
        "hardware_requires_arm": True,
        "hardware_output_without_arm": False if not args.arm_alerts else mgr.hardware_available,
        "manager": mgr.snapshot(),
        "events": events,
        "no_nano_control": True,
        "no_voice_commands": True,
        "web_remote_arm_allowed": False,
    }
    j = rdir / f"alerts_selftest_{ts}.json"
    m = rdir / f"alerts_selftest_{ts}.md"
    log = ldir / f"alerts_selftest_{ts}.txt"
    j.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    m.write_text("\n".join([
        "# RC12 Intel-side Alerts Selftest",
        "",
        f"- status: `{status}`",
        f"- software_only: `{args.software_only}`",
        f"- arm_alerts: `{args.arm_alerts}`",
        "- hardware output requires: `--arm-alerts`",
        "- Nano / Arduino control: `False`",
        "- voice commands sent: `False`",
        f"- hardware_available: `{mgr.hardware_available}`",
        f"- events: `{len(events)}`",
    ]) + "\n", encoding="utf-8")
    log.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in events) or "no events", encoding="utf-8")
    print(f"alerts_selftest_json={j}")
    print(f"alerts_selftest_md={m}")
    print(f"alerts_selftest_log={log}")
    print(f"RC12_ALERTS_SELFTEST_{status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
