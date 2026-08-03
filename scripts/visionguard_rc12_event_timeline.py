#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.ops.rc12_event_timeline import build_timeline


def main() -> int:
    p = argparse.ArgumentParser(description="Generate RC12 event timeline")
    p.add_argument("--out-json", default="reports/rc12/event_timeline.json")
    p.add_argument("--out-md", default="reports/rc12/event_timeline.md")
    args = p.parse_args()
    events = build_timeline(ROOT)
    out_json = ROOT / args.out_json
    out_md = ROOT / args.out_md
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8")
    out_md.write_text("# RC12 Event Timeline\n\n" + "\n".join(f"- {e['kind']}: {e['message']} ({e['source']})" for e in events) + "\n", encoding="utf-8")
    print(f"RC12_EVENT_TIMELINE_SAVED json={out_json} md={out_md} events={len(events)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

