from __future__ import annotations

from typing import Any
import itertools
import logging
import select
import sys
import time

from visionguard.config import SerialSettings
from visionguard.types import VoiceCommand


LOGGER = logging.getLogger(__name__)


class VoiceModule:
    def __init__(self, config: dict[str, Any], mock: bool | None = None) -> None:
        self.config = config
        self.mode = str(config.get("mode", "mock" if mock else "real")).lower()
        self.mock = bool(mock if mock is not None else self.mode == "mock")
        self.interface = str(config.get("interface", "uart"))
        self.commands = [str(v) for v in config.get("commands", ["none", "stop", "left", "right", "rear", "quiet", "demo"])]
        self.keyboard_input = bool(config.get("keyboard_input", True))
        self.mock_random_commands = bool(config.get("mock_random_commands", False))
        self.settings = SerialSettings.from_dict(config)
        self.serial: Any | None = None
        self._cycle = itertools.cycle(self.commands)
        self._last_auto_s = 0.0
        self._last_command: str | None = None

    def open(self) -> None:
        if self.mock:
            LOGGER.info("Voice module opened in mock mode, interface=%s", self.interface)
            return
        try:
            serial_mod = _import_serial()
            self.serial = serial_mod.Serial(
                port=self.settings.port,
                baudrate=self.settings.baudrate,
                bytesize=self.settings.bytesize,
                parity=self.settings.parity,
                stopbits=self.settings.stopbits,
                timeout=self.settings.timeout_s,
            )
            LOGGER.info("Voice serial opened on %s", self.settings.port)
        except Exception as exc:
            LOGGER.warning("Voice serial unavailable on %s: %s; using mock commands", self.settings.port, exc)
            self.mock = True

    def read(self) -> VoiceCommand:
        if self.keyboard_input:
            command = self._read_keyboard_nonblocking()
            if command:
                return VoiceCommand(time.time(), command, 1.0)
        if self.mock:
            now = time.time()
            if not self.mock_random_commands:
                return VoiceCommand(now, None, 0.0)
            if now - self._last_auto_s >= 3.0 or self._last_command is None:
                self._last_command = next(self._cycle)
                self._last_auto_s = now
                if self._last_command == "none":
                    return VoiceCommand(now, None, 0.0)
                return VoiceCommand(now, self._last_command, 0.82)
            return VoiceCommand(now, None, 0.0)
        if self.serial is None:
            self.open()
        if self.serial is None:
            return VoiceCommand(time.time(), None, 0.0)
        try:
            line = self.serial.readline()
        except Exception as exc:
            LOGGER.warning("Voice serial read failed: %s", exc)
            return VoiceCommand(time.time(), None, 0.0)
        if not line:
            return VoiceCommand(time.time(), None, 0.0)
        command = line.decode("utf-8", errors="ignore").strip().lower()
        confidence = 1.0 if command in self.commands else 0.4
        if command == "none":
            return VoiceCommand(time.time(), None, 0.0)
        return VoiceCommand(time.time(), command or None, confidence)

    def close(self) -> None:
        if self.serial is not None:
            self.serial.close()
            self.serial = None

    def release(self) -> None:
        self.close()

    def _read_keyboard_nonblocking(self) -> str | None:
        if not sys.stdin or not sys.stdin.isatty():
            return None
        try:
            ready, _, _ = select.select([sys.stdin], [], [], 0.0)
        except Exception:
            return None
        if not ready:
            return None
        value = sys.stdin.readline().strip().lower()
        if not value:
            return None
        if value not in self.commands:
            LOGGER.warning("Ignoring unsupported voice command from keyboard: %s", value)
            return None
        return None if value == "none" else value


def _import_serial() -> Any:
    try:
        import serial
    except ImportError as exc:
        raise RuntimeError("pyserial is required for voice real mode") from exc
    return serial
