from __future__ import annotations

from visionguard.ui.final_theme import CLASS_COLOR, FINAL_COLORS, STATUS_COLOR

V4_COLORS = dict(FINAL_COLORS)
V4_COLORS.update({"pseudo": (255, 210, 120), "npu": (120, 255, 190)})

__all__ = ["V4_COLORS", "STATUS_COLOR", "CLASS_COLOR"]

