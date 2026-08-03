from __future__ import annotations

from typing import Any
import logging

from visionguard.alert.types import AlertCommand

LOGGER = logging.getLogger(__name__)


class GPIOAlertOutput:
    """GPIO/PWM alert shell for future motor, buzzer, and LED hardware.

    Real pin driving remains disabled unless mode=real, pins are configured, and a
    GPIO backend is available. Default behavior is dry-run for hardware safety.
    """

    def __init__(self, config: dict[str, Any] | None = None, dry_run: bool = True) -> None:
        self.config = config or {}
        self.dry_run = dry_run or str(self.config.get("mode", "mock")).lower() != "real"
        self.backend: Any | None = None
        self.opened = False

    def open(self) -> None:
        pins = [self.config.get("left_motor_pin"), self.config.get("right_motor_pin"), self.config.get("buzzer_pin"), self.config.get("led_pin")]
        if not any(pin is not None for pin in pins):
            LOGGER.warning("Alert GPIO pins are not configured; staying in dry-run mode")
            self.dry_run = True
            self.opened = True
            return
        try:
            import gpiod  # type: ignore
            self.backend = gpiod
            self.opened = True
            LOGGER.info("GPIO alert backend available; pin drive implementation pending DK-2500 validation")
        except Exception as exc:
            LOGGER.warning("GPIO backend unavailable (%s); staying in dry-run mode", exc)
            self.dry_run = True
            self.opened = True

    def apply(self, command: AlertCommand) -> None:
        if self.dry_run or self.backend is None:
            LOGGER.info(
                "Alert dry-run: pattern=%s left=%.2f right=%.2f buzzer=%s led=%s/%s suppressed=%s reason=%s",
                command.pattern,
                command.left_motor_strength,
                command.right_motor_strength,
                command.buzzer_enabled,
                command.led_enabled,
                command.led_mode,
                command.suppressed,
                command.reason,
            )
            return
        LOGGER.warning("GPIO alert real drive is still blocked until pin mapping and load drivers are validated")

    def close(self) -> None:
        self.opened = False

    def release(self) -> None:
        self.close()
