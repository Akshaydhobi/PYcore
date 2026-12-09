"""System lifecycle state and transition management."""

from enum import Enum, auto

from pycore.errors import LifecycleError


class LifecycleState(Enum):
    """States supported by the initial system lifecycle."""

    NEW = auto()
    STARTING = auto()
    RUNNING = auto()
    STOPPING = auto()
    STOPPED = auto()


class LifecycleManager:
    """Enforce valid startup and shutdown transitions."""

    def __init__(self) -> None:
        self._state = LifecycleState.NEW

    @property
    def state(self) -> LifecycleState:
        """Return the current lifecycle state."""
        return self._state

    def start(self) -> None:
        """Transition from NEW or STOPPED through startup to RUNNING."""
        if self._state not in {LifecycleState.NEW, LifecycleState.STOPPED}:
            raise LifecycleError(f"Cannot start from lifecycle state {self._state.name}.")
        self._state = LifecycleState.STARTING
        self._state = LifecycleState.RUNNING

    def stop(self) -> None:
        """Transition from RUNNING through shutdown to STOPPED."""
        if self._state is not LifecycleState.RUNNING:
            raise LifecycleError(f"Cannot stop from lifecycle state {self._state.name}.")
        self._state = LifecycleState.STOPPING
        self._state = LifecycleState.STOPPED
