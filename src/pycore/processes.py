"""Deterministic simulated process management."""

from dataclasses import dataclass, field
from enum import Enum

from pycore.errors import PyCoreError


class ProcessError(PyCoreError):
    """Raised for invalid simulated process operations."""


class ProcessState(str, Enum):
    READY = "ready"
    RUNNING = "running"
    SUSPENDED = "suspended"
    TERMINATED = "terminated"


@dataclass
class ProcessControlBlock:
    pid: int
    name: str
    burst_ticks: int
    priority: int = 0
    state: ProcessState = ProcessState.READY
    executed_ticks: int = 0
    metrics: dict[str, int] = field(default_factory=dict)

    @property
    def remaining_ticks(self) -> int:
        return self.burst_ticks - self.executed_ticks


class ProcessRegistry:
    """Own process-control-block lookup and stable registration order."""

    def __init__(self) -> None:
        self._processes: dict[int, ProcessControlBlock] = {}

    def register(self, process: ProcessControlBlock) -> None:
        if process.pid in self._processes:
            raise ProcessError(f"Process id is already registered: {process.pid}")
        self._processes[process.pid] = process

    def get(self, pid: int) -> ProcessControlBlock:
        try:
            return self._processes[pid]
        except KeyError as error:
            raise ProcessError(f"Unknown process id: {pid}") from error

    def all(self) -> tuple[ProcessControlBlock, ...]:
        return tuple(self._processes.values())


class ProcessManager:
    """Maintain process identities and simulated state transitions."""

    def __init__(self) -> None:
        self._next_pid = 1
        self.registry = ProcessRegistry()

    def create(self, name: str, burst_ticks: int, priority: int = 0) -> ProcessControlBlock:
        if not name.strip() or burst_ticks < 1:
            raise ValueError("Process name and positive burst duration are required.")
        process = ProcessControlBlock(self._next_pid, name, burst_ticks, priority)
        self.registry.register(process)
        self._next_pid += 1
        return process

    def get(self, pid: int) -> ProcessControlBlock:
        return self.registry.get(pid)

    def suspend(self, pid: int) -> None:
        process = self.get(pid)
        if process.state not in {ProcessState.READY, ProcessState.RUNNING}:
            raise ProcessError(f"Cannot suspend process in state {process.state.value}.")
        process.state = ProcessState.SUSPENDED

    def resume(self, pid: int) -> None:
        process = self.get(pid)
        if process.state is not ProcessState.SUSPENDED:
            raise ProcessError("Only suspended processes can be resumed.")
        process.state = ProcessState.READY

    def terminate(self, pid: int) -> None:
        process = self.get(pid)
        if process.state is ProcessState.TERMINATED:
            raise ProcessError("Process is already terminated.")
        process.state = ProcessState.TERMINATED

    def execute(self, pid: int, ticks: int = 1) -> int:
        process = self.get(pid)
        if process.state is not ProcessState.READY:
            raise ProcessError("Only ready processes can execute.")
        if ticks < 1 or ticks > process.remaining_ticks:
            raise ValueError("Execution ticks must fit the remaining process burst.")
        process.state = ProcessState.RUNNING
        process.executed_ticks += ticks
        process.state = (
            ProcessState.TERMINATED
            if process.remaining_ticks == 0
            else ProcessState.READY
        )
        return process.remaining_ticks

    def list_processes(self) -> tuple[ProcessControlBlock, ...]:
        return self.registry.all()
