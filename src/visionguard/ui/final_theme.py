from __future__ import annotations

from visionguard.ui.operator_theme import CLASS_COLOR, COLORS, STATUS_COLOR

FINAL_COLORS = dict(COLORS)
FINAL_COLORS.update(
    {
        "bg": (6, 8, 12),
        "panel": (18, 23, 31),
        "panel2": (11, 15, 21),
        "accent": (92, 236, 238),
    }
)

__all__ = ["FINAL_COLORS", "STATUS_COLOR", "CLASS_COLOR"]

