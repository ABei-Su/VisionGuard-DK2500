"""RC11 lightweight web performance helpers."""

from __future__ import annotations

import time
from dataclasses import dataclass, asdict
from typing import Any, Dict


@dataclass
class RC11WebPerf:
    started_ts: float = time.time()
    api_requests: int = 0
    frame_requests: int = 0
    last_state_age_ms: float = 0.0
    target_poll_ms: int = 1000
    target_frame_fps: float = 2.0
    lite_mode_supported: bool = True

    def to_dict(self) -> Dict[str, Any]:
        out = asdict(self)
        out["uptime_s"] = max(0.0, time.time() - self.started_ts)
        return out
