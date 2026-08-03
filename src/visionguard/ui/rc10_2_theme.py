"""RC10.2 productization theme.

Display-only palette and typography helpers. This module does not change
fusion, sensor parsing, alerts, voice control, or model loading.
"""

from __future__ import annotations

from typing import Dict, Tuple

Color = Tuple[int, int, int]


def theme(name: str = "product") -> Dict[str, Color]:
    if name == "high-contrast":
        return {
            "bg": (2, 6, 12),
            "panel": (12, 19, 30),
            "panel_alt": (22, 33, 48),
            "glass": (26, 42, 61),
            "border": (84, 118, 154),
            "text": (248, 251, 255),
            "muted": (166, 184, 204),
            "ok": (36, 228, 132),
            "warn": (255, 194, 66),
            "danger": (255, 72, 86),
            "no_fix": (83, 180, 255),
            "off": (98, 112, 130),
            "info": (84, 214, 235),
            "record": (255, 64, 78),
            "demo": (156, 118, 255),
            "accent": (56, 154, 255),
            "grid": (34, 49, 68),
        }
    return {
        "bg": (5, 10, 18),
        "panel": (13, 22, 34),
        "panel_alt": (21, 34, 50),
        "glass": (27, 45, 65),
        "border": (50, 73, 98),
        "text": (236, 244, 252),
        "muted": (142, 164, 188),
        "ok": (38, 213, 125),
        "warn": (245, 177, 60),
        "danger": (239, 65, 82),
        "no_fix": (75, 161, 226),
        "off": (78, 92, 110),
        "info": (68, 201, 222),
        "record": (242, 62, 76),
        "demo": (133, 102, 238),
        "accent": (53, 145, 238),
        "grid": (28, 43, 62),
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
