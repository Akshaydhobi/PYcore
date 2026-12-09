import pytest

from pycore.errors import LifecycleError
from pycore.lifecycle import LifecycleManager, LifecycleState


def test_lifecycle_runs_valid_transitions() -> None:
    lifecycle = LifecycleManager()
    assert lifecycle.state is LifecycleState.NEW

    lifecycle.start()
    assert lifecycle.state is LifecycleState.RUNNING

    lifecycle.stop()
    assert lifecycle.state is LifecycleState.STOPPED


def test_lifecycle_rejects_invalid_transitions() -> None:
    lifecycle = LifecycleManager()

    with pytest.raises(LifecycleError, match="Cannot stop"):
        lifecycle.stop()

    lifecycle.start()
    with pytest.raises(LifecycleError, match="Cannot start"):
        lifecycle.start()
