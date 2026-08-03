from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def root_path(path: str | Path) -> Path:
    value = Path(path)
    return value if value.is_absolute() else ROOT / value


def ensure_parent(path: str | Path) -> Path:
    value = root_path(path)
    value.parent.mkdir(parents=True, exist_ok=True)
    return value


def ensure_dir(path: str | Path) -> Path:
    value = root_path(path)
    value.mkdir(parents=True, exist_ok=True)
    return value

