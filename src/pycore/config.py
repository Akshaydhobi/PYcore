"""Validated system configuration loading."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pycore.errors import ConfigurationError


@dataclass(frozen=True)
class SystemConfig:
    """Immutable configuration for the simulator foundation."""

    name: str = "PyCore OS"
    data_dir: Path = Path("data")
    log_level: str = "INFO"


class ConfigManager:
    """Load defaults or validated settings from an optional TOML file."""

    _SYSTEM_KEYS = {"name", "data_dir"}
    _LOGGING_KEYS = {"level"}
    _LOG_LEVELS = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}

    def load(self, config_path: Path | None = None) -> SystemConfig:
        """Load and validate configuration, or return defaults when omitted."""
        if config_path is None:
            return SystemConfig()
        if not config_path.is_file():
            raise ConfigurationError(f"Configuration file does not exist: {config_path}")

        try:
            with config_path.open("rb") as config_file:
                data = tomllib.load(config_file)
        except (OSError, tomllib.TOMLDecodeError) as error:
            raise ConfigurationError(f"Unable to read configuration: {error}") from error

        if not isinstance(data, dict):
            raise ConfigurationError("Configuration root must be a TOML table.")
        self._validate_keys(data, {"system", "logging"}, "root")
        system = self._table(data, "system")
        logging_config = self._table(data, "logging")
        self._validate_keys(system, self._SYSTEM_KEYS, "system")
        self._validate_keys(logging_config, self._LOGGING_KEYS, "logging")

        name = system.get("name", "PyCore OS")
        data_dir = system.get("data_dir", "data")
        log_level = logging_config.get("level", "INFO")
        if not isinstance(name, str) or not name.strip():
            raise ConfigurationError("system.name must be a non-empty string.")
        if not isinstance(data_dir, str) or not data_dir.strip():
            raise ConfigurationError("system.data_dir must be a non-empty string.")
        if not isinstance(log_level, str) or log_level.upper() not in self._LOG_LEVELS:
            allowed = ", ".join(sorted(self._LOG_LEVELS))
            raise ConfigurationError(f"logging.level must be one of: {allowed}.")

        return SystemConfig(
            name=name.strip(),
            data_dir=Path(data_dir),
            log_level=log_level.upper(),
        )

    @staticmethod
    def _table(data: dict[str, Any], key: str) -> dict[str, Any]:
        value = data.get(key, {})
        if not isinstance(value, dict):
            raise ConfigurationError(f"{key} must be a TOML table.")
        return value

    @staticmethod
    def _validate_keys(data: dict[str, Any], allowed: set[str], section: str) -> None:
        unknown = set(data) - allowed
        if unknown:
            names = ", ".join(sorted(unknown))
            raise ConfigurationError(f"Unknown key(s) in {section}: {names}.")
