from pathlib import Path

import pytest

from pycore.config import ConfigManager, SystemConfig
from pycore.errors import ConfigurationError


def test_load_without_file_returns_defaults() -> None:
    assert ConfigManager().load() == SystemConfig()


def test_invalid_log_level_is_rejected(tmp_path: Path) -> None:
    config_path = tmp_path / "pycore.toml"
    config_path.write_text('[logging]\nlevel = "TRACE"\n', encoding="utf-8")

    with pytest.raises(ConfigurationError, match="logging.level"):
        ConfigManager().load(config_path)


def test_unknown_configuration_key_is_rejected(tmp_path: Path) -> None:
    config_path = tmp_path / "pycore.toml"
    config_path.write_text('[system]\nmode = "experimental"\n', encoding="utf-8")

    with pytest.raises(ConfigurationError, match="Unknown key"):
        ConfigManager().load(config_path)
