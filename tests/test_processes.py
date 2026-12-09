import pytest

from pycore.errors import LifecycleError
from pycore.processes import ProcessError, ProcessManager, ProcessState


def test_process_lifecycle_and_deterministic_execution() -> None:
    manager = ProcessManager()
    process = manager.create("simulation", 3)
    assert process.pid == 1
    manager.suspend(process.pid)
    assert process.state is ProcessState.SUSPENDED
    manager.resume(process.pid)
    manager.execute(process.pid, 2)
    assert process.remaining_ticks == 1
    manager.execute(process.pid)
    assert process.state is ProcessState.TERMINATED


def test_process_rejects_invalid_transitions_and_oversized_execution() -> None:
    manager = ProcessManager()
    process = manager.create("simulation", 2)

    with pytest.raises(ValueError):
        manager.execute(process.pid, 3)
    manager.terminate(process.pid)
    with pytest.raises(ProcessError, match="Cannot suspend"):
        manager.suspend(process.pid)
