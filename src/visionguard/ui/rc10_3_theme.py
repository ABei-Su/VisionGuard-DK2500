"""RC10.3 blue-black product theme.

Display-only. No fusion, sensor, alert, STM32, voice, or model changes.
"""

from __future__ import annotations

from typing import Dict, Tuple

Color = Tuple[int, int, int]


def theme(name: str = "product") -> Dict[str, Color]:
    if name == "high-contrast":
        return {
            "bg": (1, 8, 18),
            "panel": (8, 20, 36),
            "panel_alt": (12, 31, 55),
            "glass": (18, 48, 78),
            "border": (45, 91, 133),
            "text": (244, 250, 255),
            "muted": (158, 181, 205),
            "ok": (36, 230, 141),
            "warn": (255, 194, 69),
            "danger": (255, 63, 82),
            "no_fix": (80, 184, 255),
            "off": (89, 108, 130),
            "info": (77, 220, 246),
            "record": (255, 64, 88),
            "demo": (136, 111, 255),
            "accent": (36, 164, 255),
            "grid": (20, 45, 72),
        }
    return {
        "bg": (4, 13, 26),
        "panel": (10, 24, 43),
        "panel_alt": (13, 34, 61),
        "glass": (17, 51, 82),
        "border": (34, 61, 92),
        "text": (233, 243, 252),
        "muted": (135, 164, 194),
        "ok": (42, 220, 136),
        "warn": (248, 184, 62),
        "danger": (242, 66, 86),
        "no_fix": (72, 168, 238),
        "off": (76, 96, 119),
        "info": (64, 210, 236),
        "record": (244, 64, 86),
        "demo": (132, 104, 246),
        "accent": (42, 151, 246),
        "grid": (20, 39, 62),
    }


def status_color(status: object, colors: Dict[str, Color]) -> Color:
    value = str(status or "").upper()
    if "DANGER" in value or "FAIL" in value or "ERROR" in value:
        return colors["danger"]
    if "WARN" in value or "WARNING" in value:
        return colors["warn"]
    if "NO_FIX" in value or "STALE" in value:
        return colors["no_fix"]
    if "OK" in value or "FIX" in value or "PASS" in value:
        return colors["ok"]
    if "DEMO" in value or "SIMULATED" in value:
        return colors["demo"]
    if "OFF" in value or "UNAVAILABLE" in value or "UNKNOWN" in value:
        return colors["off"]
    return colors["info"]
