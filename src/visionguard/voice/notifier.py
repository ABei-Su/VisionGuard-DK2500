from __future__ import annotations

from dataclasses import dataclass


class BaseNotifier:
    enabled = False

    def send(self, message: str, level: str = "info") -> dict:
        raise NotImplementedError


class NullNotifier(BaseNotifier):
    enabled = False

    def send(self, message: str, level: str = "info") -> dict:
        return {"sent": False, "enabled": False, "reason": "NULL_NOTIFIER", "message": message, "level": level}


class LogNotifier(BaseNotifier):
    enabled = True

    def send(self, message: str, level: str = "info") -> dict:
        print(f"NOTIFIER_LOG level={level} message={message}")
        return {"sent": True, "enabled": True, "type": "log", "message": message, "level": level}


@dataclass
class VoiceModuleNotifier(BaseNotifier):
    port: str = ""
    enabled: bool = False

    def send(self, message: str, level: str = "info") -> dict:
        # Intentionally disabled for RC9: no protocol document is available and
        # this class must not write unknown commands to the module.
        return {
            "sent": False,
            "enabled": False,
            "reason": "VOICE_MODULE_PROTOCOL_UNKNOWN_DISABLED",
            "port": self.port,
            "message": message,
            "level": level,
        }
