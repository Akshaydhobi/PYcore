"""Centralized logging setup."""

import logging


def configure_logging(level: str) -> logging.Logger:
    """Configure and return the application logger without duplicate handlers."""
    logger = logging.getLogger("pycore")
    logger.setLevel(level)
    logger.propagate = False

    if not any(getattr(handler, "_pycore_handler", False) for handler in logger.handlers):
        handler = logging.StreamHandler()
        handler._pycore_handler = True  # type: ignore[attr-defined]
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)

    return logger
