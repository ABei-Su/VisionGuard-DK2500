from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .project_paths import root_path


def read_json(path: str | Path, default: Any = None) -> Any:
    resolved = root_path(path)
    if not resolved.exists():
        return default
    try:
        return json.loads(resolved.read_text(encoding="utf-8"))
    except Exception:
        return default


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    resolved = root_path(path)
    if not resolved.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in resolved.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            continue
    return rows


def benchmark_device(payloads: list[dict[str, Any]], device: str) -> dict[str, Any] | None:
    for payload in payloads:
        for row in payload.get("results", []) if isinstance(payload, dict) else []:
            if row.get("device") == device:
                return row
    return None


def average(rows: list[dict[str, Any]], field: str) -> float | None:
    values = [float(row[field]) for row in rows if row.get(field) is not None]
    if not values:
        return None
    return sum(values) / len(values)

