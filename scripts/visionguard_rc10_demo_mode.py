#!/usr/bin/env python3
"""VisionGuard RC10 demo/simulation state runner."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.demo.rc10_demo_state import SCENARIOS, demo_snapshot
from visionguard.web.rc10_state import write_state_json


def main() -> int:
    parser = argparse.ArgumentParser(description="VisionGuard RC10 demo mode")
    parser.add_argument("--scenario", choices=SCENARIOS, default="fusion_danger_demo")
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--state-json", default="reports/rc10/demo_state.json")
    args = parser.parse_args()

    start = time.monotonic()
    while True:
        elapsed = time.monotonic() - start
        if args.seconds > 0 and elapsed >= args.seconds:
            break
        state = demo_snapshot(elapsed, args.scenario)
        write_state_json(state, ROOT / args.state_json)
        print(
            "RC10_DEMO_STATE "
            f"scenario={args.scenario} elapsed={elapsed:.1f} demo_mode=True "
            f"simulated_data=True not_real_world_validation=True final={state['final_risk']['status']}"
        )
        time.sleep(1.0)
    print(f"RC10_DEMO_MODE_DONE state_json={args.state_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
