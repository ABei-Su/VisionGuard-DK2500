#!/usr/bin/env python3
"""Replay RC4 JSONL metrics and summarize navigation state fields."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Replay RC4 nav metrics JSONL and write summary report.")
    parser.add_argument("--input", default="reports/rc4_live_metrics.jsonl")
    parser.add_argument("--output-json", default="reports/rc4_nav_replay.json")
    parser.add_argument("--output-md", default="reports/rc4_nav_replay.md")
    args = parser.parse_args()
    path = Path(args.input)
    rows = []
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    statuses = Counter(row.get("status", "UNKNOWN") for row in rows)
    moving = Counter(row.get("moving_state", "UNKNOWN") for row in rows)
    payload = {"input": str(path), "frames": len(rows), "risk_status": dict(statuses), "moving_state": dict(moving)}
    Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output_json).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    Path(args.output_md).write_text(f"# RC4 Navigation Replay\n\nFrames: {len(rows)}\n\nRisk status: {dict(statuses)}\n\nMoving state: {dict(moving)}\n", encoding="utf-8")
    print("RC4_REPLAY_FRAMES=" + str(len(rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
