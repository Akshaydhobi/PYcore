from pathlib import Path

import pytest

from pycore.bootstrap import BootstrapManager
from pycore.__main__ import main
from pycore.lifecycle import LifecycleState


def test_bootstrap_starts_and_stops_system() -> None:
    bootstrap = BootstrapManager()

    config = bootstrap.start()
    assert config.name == "PyCore OS"
    assert bootstrap.lifecycle.state is LifecycleState.RUNNING

    bootstrap.stop()
    assert bootstrap.lifecycle.state is LifecycleState.STOPPED


def test_bootstrap_loads_configuration(tmp_path: Path) -> None:
    config_path = tmp_path / "pycore.toml"
    config_path.write_text(
        '[system]\nname = "Research Core"\ndata_dir = "var/data"\n'
        '[logging]\nlevel = "debug"\n',
        encoding="utf-8",
    )

    bootstrap = BootstrapManager(config_path=config_path)
    config = bootstrap.start()

    assert config.name == "Research Core"
    assert config.data_dir == Path("var/data")
    assert config.log_level == "DEBUG"


def test_cli_returns_error_for_missing_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    missing_config = tmp_path / "missing.toml"
    monkeypatch.setattr("sys.argv", ["pycore", "--config", str(missing_config)])

    assert main() == 1
