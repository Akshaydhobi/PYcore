"""Typed exceptions raised by PyCore OS."""


class PyCoreError(Exception):
    """Base class for expected PyCore OS errors."""


class ConfigurationError(PyCoreError):
    """Raised when system configuration cannot be loaded or validated."""


class LifecycleError(PyCoreError):
    """Raised when a requested lifecycle transition is invalid."""
