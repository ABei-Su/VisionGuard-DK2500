from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import logging

import yaml


LOGGER = logging.getLogger(__name__)


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def default_config_path() -> Path:
    return project_root() / "configs" / "hardware.yaml"


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    config_path = Path(path) if path else default_config_path()
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config root must be a mapping: {config_path}")
    return data


def get_nested(config: dict[str, Any], dotted_key: str, default: Any = None) -> Any:
    value: Any = config
    for part in dotted_key.split("."):
        if not isinstance(value, dict) or part not in value:
            return default
        value = value[part]
    return value


def setup_logging(config: dict[str, Any] | None = None, level: str | None = None) -> None:
    selected = level or get_nested(config or {}, "global.log_level", None) or get_nested(config or {}, "project.log_level", "INFO")
    numeric_level = getattr(logging, str(selected).upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        force=True,
    )


def global_mode(config: dict[str, Any]) -> str:
    return str(get_nested(config, "global.mode", "mock")).lower()


def component_mode(config: dict[str, Any], component: dict[str, Any] | None = None) -> str:
    if component and component.get("mode"):
        return str(component["mode"]).lower()
    if component and "mock" in component:
        return "mock" if component.get("mock") else "real"
    return global_mode(config)


def should_mock(config: dict[str, Any], component: dict[str, Any] | None = None, force_mock: bool | None = None) -> bool:
    if force_mock is not None:
        return force_mock
    return component_mode(config, component) == "mock"


def coerce_input_size(value: Any, default: int = 640) -> tuple[int, int]:
    if isinstance(value, dict):
        return int(value.get("width", default)), int(value.get("height", default))
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        return int(value[0]), int(value[1])
    size = int(value or default)
    return size, size


@dataclass(frozen=True)
class SerialSettings:
    port: str
    baudrate: int
    bytesize: int = 8
    parity: str = "N"
    stopbits: int = 1
    timeout_s: float = 0.1

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SerialSettings":
        return cls(
            port=str(data.get("port", "")),
            baudrate=int(data.get("baudrate", 115200)),
            bytesize=int(data.get("bytesize", 8)),
            parity=str(data.get("parity", "N")),
            stopbits=int(data.get("stopbits", 1)),
            timeout_s=float(data.get("timeout_s", 0.1)),
        )
