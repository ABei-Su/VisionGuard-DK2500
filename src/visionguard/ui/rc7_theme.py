from __future__ import annotations

# OpenCV uses BGR tuples.
DARK = {
    "bg": (10, 14, 20),
    "bg_alt": (14, 20, 30),
    "panel": (24, 31, 42),
    "panel_alt": (30, 39, 52),
    "panel2": (20, 27, 38),
    "border": (66, 78, 96),
    "line": (58, 70, 88),
    "text": (238, 243, 248),
    "muted": (153, 167, 184),
    "subtle": (93, 107, 126),
    "ok": (98, 224, 142),
    "warn": (32, 186, 255),
    "warning": (32, 186, 255),
    "danger": (64, 82, 244),
    "no_fix": (235, 183, 90),
    "off": (116, 126, 139),
    "info": (230, 175, 90),
    "display": (218, 154, 104),
    "record": (70, 75, 245),
    "replay": (224, 125, 214),
    "cyan": (210, 220, 90),
    "white": (255, 255, 255),
    "black": (0, 0, 0),
}

HIGH_CONTRAST = dict(
    DARK,
    bg=(0, 0, 0),
    bg_alt=(6, 6, 6),
    panel=(20, 20, 20),
    panel_alt=(32, 32, 32),
    panel2=(12, 12, 12),
    border=(160, 160, 160),
    text=(255, 255, 255),
    muted=(210, 210, 210),
    ok=(80, 255, 80),
    warn=(0, 255, 255),
    warning=(0, 255, 255),
    danger=(0, 0, 255),
    no_fix=(255, 200, 80),
    off=(150, 150, 150),
)

FONTS = {
    "title": 0.86,
    "subtitle": 0.46,
    "section": 0.58,
    "body": 0.43,
    "small": 0.34,
    "metric": 1.05,
    "hero": 1.55,
}


def theme(name: str) -> dict[str, tuple[int, int, int]]:
    return HIGH_CONTRAST if str(name).lower() == "high-contrast" else DARK


def status_color(status: str, colors: dict[str, tuple[int, int, int]]) -> tuple[int, int, int]:
    s = str(status or "").upper()
    if s in {"OK", "SAFE", "CLEAR", "G60_FIX", "H30_OK", "FIX_OK", "PASS"}:
        return colors["ok"]
    if s in {"WARNING", "WARN", "FIX_POOR"}:
        return colors["warn"]
    if s in {"DANGER", "FAIL", "INVALID", "ERROR"}:
        return colors["danger"]
    if "NO_FIX" in s or s in {"G60_NO_FIX", "NO FIX"}:
        return colors["no_fix"]
    if "DISPLAY" in s:
        return colors["display"]
    if s in {"OFF", "UNAVAILABLE", "LOST", "STALE"}:
        return colors["off"]
    if s in {"UNKNOWN", "N/A", "WAITING"}:
        return colors["info"]
    return colors.get("muted", (150, 150, 150))
