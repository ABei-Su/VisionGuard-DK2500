from __future__ import annotations

from typing import Any
import logging

from visionguard.alert.types import AlertCommand

LOGGER = logging.getLogger(__name__)


class MockAlertOutput:
    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self.config = config or {}
        self.mode = str(self.config.get("mode", "mock")).lower()
        self.last_command = AlertCommand()
        self.opened = False

    def open(self) -> None:
        self.opened = True
        LOGGER.info("Alert output opened in mock mode")

    def apply(self, command: AlertCommand) -> None:
        self.last_command = command
        LOGGER.debug(
            "Mock alert pattern=%s left=%.2f right=%.2f buzzer=%s led=%s/%s repeat=%.1fhz suppressed=%s reason=%s",
            command.pattern,
            command.left_motor_strength,
            command.right_motor_strength,
            command.buzzer_enabled,
            command.led_enabled,
            command.led_mode,
            command.repeat_hz,
            command.suppressed,
            command.reason,
        )

    def close(self) -> None:
        self.opened = False

    def release(self) -> None:
        self.close()
