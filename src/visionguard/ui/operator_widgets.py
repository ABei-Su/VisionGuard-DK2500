from __future__ import annotations

import cv2
import numpy as np

from visionguard.ui.operator_theme import COLORS


def fill_panel(canvas: np.ndarray, rect: tuple[int, int, int, int], color: tuple[int, int, int] | None = None) -> None:
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w - 1, y + h - 1), color or COLORS["panel"], -1)


def panel_border(canvas: np.ndarray, rect: tuple[int, int, int, int], color: tuple[int, int, int], thickness: int = 1) -> None:
    x, y, w, h = rect
    cv2.rectangle(canvas, (x, y), (x + w - 1, y + h - 1), color, thickness, cv2.LINE_AA)


def put_text(
    canvas: np.ndarray,
    text: str,
    xy: tuple[int, int],
    *,
    scale: float = 0.45,
    color: tuple[int, int, int] | None = None,
    thickness: int = 1,
) -> None:
    cv2.putText(canvas, str(text), xy, cv2.FONT_HERSHEY_SIMPLEX, scale, color or COLORS["text"], thickness, cv2.LINE_AA)


def wrap_text(text: str, width: int) -> list[str]:
    words = str(text).split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if len(trial) <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]

