#!/usr/bin/env python3
"""RC10.2 Web Dashboard wrapper.

Uses the existing standard-library RC10 web server and static frontend. This
wrapper only brands/logs the RC10.2 operations entrypoint and keeps all safety
boundaries unchanged.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from visionguard_rc10_web_dashboard import main as rc10_main  # noqa: E402


if __name__ == "__main__":
    print("RC10_2_WEB_DASHBOARD_START alerts_off=True no_stm32_control=True no_voice_commands=True")
    raise SystemExit(rc10_main())
