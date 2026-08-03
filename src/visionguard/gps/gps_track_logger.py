from __future__ import annotations

import json
from pathlib import Path

from .types import GpsSample


class GpsTrackLogger:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, sample: GpsSample) -> None:
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(sample.to_dict(), ensure_ascii=False) + "\n")
