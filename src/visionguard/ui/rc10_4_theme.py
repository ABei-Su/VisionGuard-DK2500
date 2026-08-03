"""RC10.4 hard visual redesign palette.

Display-only theme. This file intentionally avoids brown/copper backgrounds.
It does not touch fusion, sensors, alerts, STM32, YOLO, or voice control.
"""

from __future__ import annotations

from typing import Dict, Tuple

Color = Tuple[int, int, int]  # OpenCV BGR


def hex_bgr(value: str) -> Color:
    value = value.strip().lstrip("#")
    r = int(value[0:2], 16)
    g = int(value[2:4], 16)
    b = int(value[4:6], 16)
    return (b, g, r)


def theme(name: str = "product") -> Dict[str, Color]:
    base = {
        "bg": hex_bgr("#050b14"),
        "bg2": hex_bgr("#07111f"),
        "panel": hex_bgr("#0f172a"),
        "panel_alt": hex_bgr("#111c2e"),
        "tile": hex_bgr("#132033"),
        "border": hex_bgr("#23324a"),
        "border_hot": hex_bgr("#2b3f5f"),
        "cyan": hex_bgr("#22d3ee"),
        "accent": hex_bgr("#38bdf8"),
        "blue": hex_bgr("#2563eb"),
        "ok": hex_bgr("#22c55e"),
        "warn": hex_bgr("#f59e0b"),
        "danger": hex_bgr("#ef4444"),
        "off": hex_bgr("#64748b"),
        "no_fix": hex_bgr("#60a5fa"),
        "demo": hex_bgr("#8b5cf6"),
        "text": hex_bgr("#e5f2ff"),
        "secondary": hex_bgr("#94a3b8"),
        "muted": hex_bgr("#64748b"),
        "grid": hex_bgr("#10233a"),
        "black": hex_bgr("#020617"),
        "white": hex_bgr("#ffffff"),
    }
    if name == "high-contrast":
        base.update(
            {
                "bg": hex_bgr("#020617"),
                "panel": hex_bgr("#07111f"),
                "tile": hex_bgr("#0b1f3a"),
                "border": hex_bgr("#38bdf8"),
                "text": hex_bgr("#ffffff"),
                "secondary": hex_bgr("#c7d2fe"),
            }
        )
    return base


def status_color(status: object, colors: Dict[str, Color]) -> Color:
    text = str(status or "").upper()
    if any(k in text for k in ("DANGER", "FAIL", "ERROR")):
        return colors["danger"]
    if any(k in text for k in ("WARN", "WARNING")):
        return colors["warn"]
    if "NO_FIX" in text or "STALE" in text:
        return colors["no_fix"]
    if any(k in text for k in ("OK", "PASS", "FIX", "READY")):
        return colors["ok"]
    if any(k in text for k in ("DEMO", "SIM")):
        return colors["demo"]
    if any(k in text for k in ("OFF", "UNKNOWN", "UNAVAILABLE", "N/A")):
        return colors["off"]
    return colors["cyan"]
