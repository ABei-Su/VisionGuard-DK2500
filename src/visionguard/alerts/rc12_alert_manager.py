"""RC12 Intel-side alert manager with manual arm safety.

This manager never controls Nano/Arduino and never sends voice commands. Hardware
output is allowed only when explicitly armed and an Intel-side output path exists.
"""
from __future__ import annotations

import json, time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = ROOT / 'configs' / 'alerts_profile.json'


@dataclass
class AlertEvent:
    timestamp: str
    level: str
    pattern: str
    hardware_attempted: bool
    hardware_success: bool
    software_output: bool
    reason: str

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__.copy()


@dataclass
class RC12AlertManager:
    config_path: Path | str = DEFAULT_CONFIG
    armed: bool = False
    log_dir: Path = ROOT / 'logs' / 'alerts'
    last_emit_s: float = 0.0
    last_event: Dict[str, Any] | None = None
    events: list[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.config_path = Path(self.config_path)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.config = self._load_config()
        alerts = self.config.get('alerts', {})
        self.enabled = bool(alerts.get('enabled', True))
        self.requires_manual_arm = bool(alerts.get('requires_manual_arm', True))
        self.rate_limit_sec = float(alerts.get('rate_limit_sec', 2.0))
        self.hardware_output = bool(alerts.get('hardware_output', False))
        self.software_output = bool(alerts.get('software_output', True))
        self.no_nano_control = bool(alerts.get('no_nano_control', True))
        self.no_voice_commands = bool(alerts.get('no_voice_commands', True))
        self.hardware_device_path = alerts.get('hardware_device_path')
        self.levels = alerts.get('levels', {}) or {}

    def _load_config(self) -> Dict[str, Any]:
        try:
            return json.loads(self.config_path.read_text(encoding='utf-8'))
        except Exception:
            return {'alerts': {'enabled': True, 'requires_manual_arm': True, 'hardware_output': False, 'software_output': True, 'no_nano_control': True, 'no_voice_commands': True, 'rate_limit_sec': 2.0}}

    def snapshot(self) -> Dict[str, Any]:
        return {
            'enabled': self.enabled,
            'armed': self.is_armed,
            'requires_manual_arm': self.requires_manual_arm,
            'hardware_output_requested': self.hardware_output,
            'hardware_output_available': self.hardware_available,
            'software_output': self.software_output,
            'no_nano_control': self.no_nano_control,
            'no_voice_commands': self.no_voice_commands,
            'rate_limit_sec': self.rate_limit_sec,
            'last_alert_event': self.last_event,
            'status': 'ARMED' if self.is_armed else 'SOFTWARE_ONLY_UNARMED',
        }

    @property
    def is_armed(self) -> bool:
        return bool(self.enabled and self.armed and (not self.requires_manual_arm or self.armed))

    @property
    def hardware_available(self) -> bool:
        return bool(self.hardware_device_path and Path(str(self.hardware_device_path)).exists())

    def handle_risk(self, level: str, reason: str = '') -> Dict[str, Any] | None:
        level = str(level or 'UNKNOWN').upper()
        if level not in {'WARNING', 'DANGER'}:
            return None
        now = time.monotonic()
        if now - self.last_emit_s < self.rate_limit_sec:
            return None
        self.last_emit_s = now
        pattern = str((self.levels.get(level) or {}).get('pattern', 'short' if level == 'WARNING' else 'triple'))
        hardware_attempted = bool(self.hardware_output and self.is_armed)
        hardware_success = False
        event_reason = reason or f'{level}_risk'
        if hardware_attempted and self.hardware_available:
            try:
                Path(str(self.hardware_device_path)).write_text(pattern, encoding='utf-8')
                hardware_success = True
            except Exception as exc:
                event_reason += f'; hardware_write_failed={exc}'
        elif hardware_attempted:
            event_reason += '; hardware_path_missing_downgraded_to_software'
        ev = AlertEvent(datetime.now().isoformat(timespec='seconds'), level, pattern, hardware_attempted, hardware_success, self.software_output, event_reason).to_dict()
        self.last_event = ev
        self.events.append(ev)
        with (self.log_dir / f'alert_event_{datetime.now().strftime("%Y%m%d")}.jsonl').open('a', encoding='utf-8') as f:
            f.write(json.dumps(ev, ensure_ascii=False) + '\n')
        return ev

    def close(self) -> None:
        if self.hardware_output and self.is_armed and self.hardware_available:
            try:
                Path(str(self.hardware_device_path)).write_text('off', encoding='utf-8')
            except Exception:
                pass
        self.last_emit_s = 0.0
