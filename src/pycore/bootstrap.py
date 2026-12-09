"""Application bootstrap orchestration."""

from pathlib import Path

from pycore.config import ConfigManager, SystemConfig
from pycore.lifecycle import LifecycleManager
from pycore.logging_config import configure_logging


class BootstrapManager:
    """Initialize configuration, logging, and lifecycle in startup order."""

    def __init__(
        self,
        config_path: Path | None = None,
        config_manager: ConfigManager | None = None,
        lifecycle: LifecycleManager | None = None,
    ) -> None:
        self._config_path = config_path
        self._config_manager = config_manager or ConfigManager()
        self.lifecycle = lifecycle or LifecycleManager()
        self.config: SystemConfig | None = None

    def start(self) -> SystemConfig:
        """Load configuration and move the system to the running state."""
        configure_logging("INFO")
        self.config = self._config_manager.load(self._config_path)
        logger = configure_logging(self.config.log_level)
        self.lifecycle.start()
        logger.info("%s started.", self.config.name)
        return self.config

    def stop(self) -> None:
        """Stop a running system."""
        self.lifecycle.stop()
        configure_logging(self.config.log_level if self.config else "INFO").info(
            "System stopped."
        )
