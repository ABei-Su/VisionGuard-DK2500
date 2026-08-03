from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OFFSET_PATH = ROOT / "configs" / "imu_bno080_offset.json"


@dataclass
class ImuZeroOffset:
    yaw_deg: float = 0.0
    pitch_deg: float = 0.0
    roll_deg: float = 0.0

    def apply(self, yaw: float | None, pitch: float | None, roll: float | None) -> tuple[float | None, float | None, float | None]:
        return (
            _wrap_angle(yaw - self.yaw_deg) if yaw is not None else None,
            pitch - self.pitch_deg if pitch is not None else None,
            roll - self.roll_deg if roll is not None else None,
        )


def load_zero_offset(path: str | Path = DEFAULT_OFFSET_PATH) -> ImuZeroOffset:
    target = Path(path)
    if not target.is_absolute():
        target = ROOT / target
    if not target.exists():
        return ImuZeroOffset()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return ImuZeroOffset(float(data.get("yaw_deg", 0.0)), float(data.get("pitch_deg", 0.0)), float(data.get("roll_deg", 0.0)))
    except Exception:
        return ImuZeroOffset()


def save_zero_offset(offset: ImuZeroOffset, path: str | Path = DEFAULT_OFFSET_PATH, *, overwrite: bool = True) -> Path:
    target = Path(path)
    if not target.is_absolute():
        target = ROOT / target
    if target.exists() and not overwrite:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(asdict(offset), indent=2), encoding="utf-8")
    return target


def _wrap_angle(value: float) -> float:
    while value <= -180.0:
        value += 360.0
    while value > 180.0:
        value -= 360.0
    return value
