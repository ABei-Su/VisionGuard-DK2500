from __future__ import annotations

from typing import Any
import time

from visionguard.alert.types import AlertCommand

_LAST_BUZZER_TS = 0.0


def reset_alert_policy_state() -> None:
    global _LAST_BUZZER_TS
    _LAST_BUZZER_TS = 0.0


def build_alert_command(spatial_state: Any | None, config: dict[str, Any] | None = None, voice_command: str | None = None) -> AlertCommand:
    cfg = config or {}
    patterns = cfg.get("patterns", {}) if isinstance(cfg.get("patterns", {}), dict) else {}
    if spatial_state is None:
        return AlertCommand(pattern="off", reason="no spatial state")
    raw_risk = str(getattr(spatial_state, "risk_level", "SAFE")).upper()
    stable_risk = str(getattr(spatial_state, "stable_risk_level", raw_risk)).upper()
    order = {"SAFE": 0, "NOTICE": 1, "WARNING": 2, "DANGER": 3}
    risk = stable_risk if order.get(stable_risk, 0) >= order.get(raw_risk, 0) else raw_risk
    zone = str(getattr(spatial_state, "primary_threat_zone", None) or getattr(spatial_state, "nearest_obstacle_zone", "") or "")
    reasons = getattr(spatial_state, "reasons", []) or []
    voice = voice_command or getattr(spatial_state, "voice_command", None)
    reason = "; ".join(str(v) for v in reasons[:2]) or risk.lower()

    if risk == "DANGER":
        if zone == "rear_left":
            cmd = AlertCommand(pattern=patterns.get("rear_left", "left_pulse"), left_motor_strength=1.0, right_motor_strength=0.25, buzzer_enabled=False, led_enabled=True, led_mode="red_pulse", duration_ms=900, repeat_hz=4.0, reason=reason)
        elif zone == "rear_right":
            cmd = AlertCommand(pattern=patterns.get("rear_right", "right_pulse"), left_motor_strength=0.25, right_motor_strength=1.0, buzzer_enabled=False, led_enabled=True, led_mode="red_pulse", duration_ms=900, repeat_hz=4.0, reason=reason)
        elif zone == "rear":
            cmd = AlertCommand(pattern="rear", left_motor_strength=0.8, right_motor_strength=0.8, buzzer_enabled=True, led_enabled=True, led_mode="red_pulse", duration_ms=700, repeat_hz=5.0, reason=reason)
        else:
            cmd = AlertCommand(pattern=patterns.get("front", "both_pulse"), left_motor_strength=1.0, right_motor_strength=1.0, buzzer_enabled=True, led_enabled=True, led_mode="red", duration_ms=1000, repeat_hz=6.0, reason=reason)
    elif risk == "WARNING":
        if zone == "rear_left":
            cmd = AlertCommand(pattern=patterns.get("rear_left", "left_pulse"), left_motor_strength=0.85, right_motor_strength=0.0, buzzer_enabled=False, led_enabled=True, led_mode="yellow_pulse", duration_ms=600, repeat_hz=3.0, reason=reason)
        elif zone == "rear_right":
            cmd = AlertCommand(pattern=patterns.get("rear_right", "right_pulse"), left_motor_strength=0.0, right_motor_strength=0.85, buzzer_enabled=False, led_enabled=True, led_mode="yellow_pulse", duration_ms=600, repeat_hz=3.0, reason=reason)
        elif zone == "rear":
            cmd = AlertCommand(pattern=patterns.get("warning", "pulse"), left_motor_strength=0.55, right_motor_strength=0.55, buzzer_enabled=False, led_enabled=True, led_mode="yellow_pulse", duration_ms=550, repeat_hz=3.0, reason=reason)
        else:
            cmd = AlertCommand(pattern=patterns.get("warning", "pulse"), left_motor_strength=0.65, right_motor_strength=0.65, buzzer_enabled=False, led_enabled=True, led_mode="yellow", duration_ms=650, repeat_hz=2.5, reason=reason)
    elif risk == "NOTICE":
        cmd = AlertCommand(pattern=patterns.get("notice", "short"), left_motor_strength=0.18, right_motor_strength=0.18, buzzer_enabled=False, led_enabled=True, led_mode="blue", duration_ms=300, repeat_hz=1.0, reason=reason)
    else:
        cmd = AlertCommand(pattern="off", reason="safe")

    if voice == "quiet":
        if cmd.buzzer_enabled:
            cmd.suppressed = True
        cmd.buzzer_enabled = False
        cmd.reason = (cmd.reason + "; quiet command suppresses buzzer").strip("; ")
    _apply_buzzer_cooldown(cmd, cfg, risk)
    return cmd


def _apply_buzzer_cooldown(cmd: AlertCommand, cfg: dict[str, Any], risk: str) -> None:
    global _LAST_BUZZER_TS
    if not cmd.buzzer_enabled:
        return
    cooldown_s = float(cfg.get("buzzer_cooldown_s", 1.5))
    now = time.time()
    if risk != "DANGER" and now - _LAST_BUZZER_TS < cooldown_s:
        cmd.buzzer_enabled = False
        cmd.suppressed = True
        cmd.reason = (cmd.reason + "; buzzer cooldown").strip("; ")
        return
    _LAST_BUZZER_TS = now
