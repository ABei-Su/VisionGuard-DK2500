from __future__ import annotations


COLORS = {
    "bg": (8, 10, 14),
    "panel": (21, 25, 32),
    "panel2": (13, 17, 23),
    "panel3": (28, 34, 42),
    "line": (75, 90, 105),
    "text": (238, 244, 248),
    "muted": (150, 165, 178),
    "safe": (45, 220, 95),
    "warning": (0, 218, 255),
    "danger": (35, 35, 235),
    "unknown": (148, 158, 168),
    "cyan": (85, 230, 235),
    "orange": (0, 150, 255),
    "yellow": (0, 230, 255),
    "green": (80, 220, 120),
    "gray": (120, 130, 138),
    "red": (45, 45, 240),
}

STATUS_COLOR = {
    "SAFE": COLORS["safe"],
    "WARNING": COLORS["warning"],
    "DANGER": COLORS["danger"],
    "UNKNOWN": COLORS["unknown"],
}

CLASS_COLOR = {
    "person": COLORS["yellow"],
    "bicycle": COLORS["orange"],
    "motorcycle": COLORS["orange"],
    "car": COLORS["cyan"],
    "bus": COLORS["cyan"],
    "truck": COLORS["cyan"],
    "dog": COLORS["green"],
    "cat": COLORS["green"],
    "traffic light": COLORS["green"],
    "stop sign": COLORS["green"],
}

