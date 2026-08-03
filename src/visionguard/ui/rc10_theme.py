"""RC10 product console theme helpers.

This is a display-only UI layer. It does not change fusion, sensor parsing,
alerts, or model loading.
"""

from __future__ import annotations

from typing import Dict, Tuple

Color = Tuple[int, int, int]


def theme(name: str = "product") -> Dict[str, Color]:
    if name == "high-contrast":
        return {
            "bg": (5, 8, 14),
            "panel": (18, 24, 34),
            "panel_alt": (27, 37, 52),
            "border": (88, 118, 148),
            "text": (245, 248, 252),
            "muted": (172, 184, 198),
            "ok": (48, 218, 126),
            "warn": (255, 193, 64),
            "danger": (255, 76, 92),
            "no_fix": (82, 178, 255),
            "off": (110, 122, 138),
            "info": (93, 205, 232),
            "record": (255, 68, 82),
            "demo": (154, 118, 255),
            "accent": (68, 158, 255),
            "grid": (45, 59, 76),
        }
    return {
        "bg": (8, 14, 22),
        "panel": (18, 27, 39),
        "panel_alt": (24, 36, 52),
        "border": (54, 75, 96),
        "text": (232, 240, 248),
        "muted": (142, 158, 176),
        "ok": (42, 205, 122),
        "warn": (244, 170, 52),
        "danger": (235, 64, 82),
        "no_fix": (79, 161, 224),
        "off": (82, 95, 110),
        "info": (72, 194, 218),
        "record": (240, 62, 72),
        "demo": (136, 102, 238),
        "accent": (56, 139, 232),
        "grid": (38, 51, 67),
    }


def status_color(status: object, colors: Dict[str, Color]) -> Color:
    value = str(status or "").upper()
    if "DANGER" in value or "FAIL" in value or "ERROR" in value:
        return colors["danger"]
    if "WARN" in value or "WARNING" in value:
        return colors["warn"]
    if "NO_FIX" in value or "STALE" in value:
        return colors["no_fix"]
    if "OK" in value or "FIX" in value or "PASS" in value or "READY" in value:
        return colors["ok"]
    if "DEMO" in value:
        return colors["demo"]
    if "OFF" in value or "UNAVAILABLE" in value or "UNKNOWN" in value:
        return colors["off"]
    return colors["info"]
