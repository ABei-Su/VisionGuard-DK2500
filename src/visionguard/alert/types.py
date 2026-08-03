from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AlertCommand:
    pattern: str = "off"
    left_motor_strength: float = 0.0
    right_motor_strength: float = 0.0
    buzzer_enabled: bool = False
    led_enabled: bool = False
    led_mode: str = "off"
    duration_ms: int = 0
    repeat_hz: float = 0.0
    suppressed: bool = False
    reason: str = ""
