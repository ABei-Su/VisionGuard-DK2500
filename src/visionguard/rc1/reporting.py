from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .project_paths import ensure_parent


def write_json(path: str | Path, data: dict[str, Any]) -> Path:
    output = ensure_parent(path)
    output.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return output


def write_markdown(path: str | Path, title: str, sections: list[tuple[str, str]]) -> Path:
    output = ensure_parent(path)
    lines = [f"# {title}", ""]
    for heading, body in sections:
        lines.extend([f"## {heading}", "", body.rstrip(), ""])
    output.write_text("\n".join(lines), encoding="utf-8")
    return output


def status_word(ok: bool) -> str:
    return "PASS" if ok else "FAIL"

