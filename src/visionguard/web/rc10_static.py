"""RC10 static asset paths."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STATIC_ROOT = ROOT / "web_static" / "rc10"


def static_path(name: str) -> Path:
    return STATIC_ROOT / name

