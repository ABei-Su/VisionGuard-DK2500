from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def write_json_report(path: str | Path, payload: dict[str, Any]) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return output


def write_markdown_report(path: str | Path, title: str, payload: dict[str, Any], *, note: str = "") -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# {title}", ""]
    if note:
        lines.extend([note, ""])
    for key, value in payload.items():
        lines.append(f"- `{key}`: {value}")
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output

