"""Composed simulator runtime and authenticated system API boundary."""

from pathlib import Path
from copy import deepcopy

from pycore.hardware.models import HardwareConfig, HardwareManager
from pycore.hardware.resources import ResourceError
from pycore.ipc import EventBus, Message, MessageQueue, SharedMemory
from pycore.memory import MemoryManager
from pycore.processes import ProcessControlBlock, ProcessManager
from pycore.research import ResearchEngine
from pycore.scheduling import Job, Scheduler, SchedulingAlgorithm
from pycore.security import Role, SecurityManager, Session
from pycore.vfs import VirtualFileSystem


class SystemAPI:
    """Expose simulator operations only after a security authorization check."""

    def __init__(
        self,
        security: SecurityManager,
        processes: ProcessManager,
        filesystem: VirtualFileSystem,
        hardware: HardwareManager,
        memory: MemoryManager,
        events: EventBus,
        messages: MessageQueue,
        shared_memory: SharedMemory,
        research: ResearchEngine,
    ) -> None:
        self.security = security
        self.processes = processes
        self.filesystem = filesystem
        self.hardware = hardware
        self.memory = memory
        self.events = events
        self.messages = messages
        self.shared_memory = shared_memory
        self.research = research
        self.scheduler = Scheduler()

    def create_process(
        self,
        token: str,
        name: str,
        burst_ticks: int,
        priority: int = 0,
        memory_bytes: int = 4096,
    ) -> ProcessControlBlock:
        self.security.require(token, "process:create", "*")
        process = self.processes.create(name, burst_ticks, priority)
        owner = str(process.pid)
        ram_allocated = False
        try:
            self.hardware.ram.allocate(owner, memory_bytes)
            ram_allocated = True
            self.memory.allocate(owner, memory_bytes)
        except (MemoryError, ResourceError, ValueError):
            if ram_allocated:
                self.hardware.ram.release(owner)
            self.processes.terminate(process.pid)
            raise
        self.events.publish("process.created", {"pid": process.pid, "name": name})
        return deepcopy(process)

    def execute_process(self, token: str, pid: int, ticks: int = 1) -> ProcessControlBlock:
        self.security.require(token, "process:execute", "*")
        process = self.processes.get(pid)
        self.processes.execute(pid, ticks)
        self.hardware.clock.advance(ticks)
        self.hardware.cpu.execute(ticks * self.hardware.cpu.frequency_mhz)
        if process.remaining_ticks == 0:
            owner = str(pid)
            self.memory.deallocate(owner)
            self.hardware.ram.release(owner)
        self.events.publish("process.executed", {"pid": pid, "ticks": ticks})
        return deepcopy(process)

    def suspend_process(self, token: str, pid: int) -> None:
        self.security.require(token, "process:manage", "*")
        self.processes.suspend(pid)

    def resume_process(self, token: str, pid: int) -> None:
        self.security.require(token, "process:manage", "*")
        self.processes.resume(pid)

    def terminate_process(self, token: str, pid: int) -> None:
        self.security.require(token, "process:terminate", "*")
        self.processes.terminate(pid)
        owner = str(pid)
        try:
            self.memory.deallocate(owner)
        except KeyError:
            pass
        try:
            self.hardware.ram.release(owner)
        except ResourceError:
            pass
        self.events.publish("process.terminated", {"pid": pid})

    def list_processes(self, token: str):
        self.security.require(token, "process:read", "*")
        return deepcopy(self.processes.list_processes())

    def create_file(self, token: str, path: str, content: bytes = b""):
        session = self.security.require(token, "file:create", path)
        return self.filesystem.create_file(path, content, owner=session.username)

    def read_file(self, token: str, path: str) -> bytes:
        session = self.security.require(token, "file:read", path)
        return self.filesystem.read_file(path, actor=session.username, role=session.role)

    def write_file(self, token: str, path: str, content: bytes) -> None:
        session = self.security.require(token, "file:write", path)
        self.filesystem.write_file(path, content, actor=session.username, role=session.role)

    def delete_file(self, token: str, path: str) -> None:
        session = self.security.require(token, "file:delete", path)
        self.filesystem.delete(path, actor=session.username, role=session.role)

    def create_directory(self, token: str, path: str) -> None:
        session = self.security.require(token, "file:create", path)
        self.filesystem.mkdir(path, owner=session.username)

    def list_directory(self, token: str, path: str = "/"):
        session = self.security.require(token, "file:read", path)
        return self.filesystem.list_directory(path, actor=session.username, role=session.role)

    def set_file_permissions(
        self,
        token: str,
        path: str,
        permissions: dict[str, tuple[str, ...]],
    ) -> None:
        session = self.security.require(token, "file:permissions", path)
        self.filesystem.set_permissions(path, permissions, session.username, session.role)

    def send_message(self, token: str, message: Message) -> None:
        self.security.require(token, "ipc:send", "*")
        self.messages.send(message)

    def write_shared_memory(self, token: str, offset: int, data: bytes) -> None:
        self.security.require(token, "ipc:shared-memory", "*")
        self.shared_memory.write(offset, data)

    def read_shared_memory(self, token: str, offset: int, size: int) -> bytes:
        self.security.require(token, "ipc:shared-memory", "*")
        return self.shared_memory.read(offset, size)

    def receive_message(self, token: str, recipient: str) -> Message:
        self.security.require(token, "ipc:receive", "*")
        return self.messages.receive(recipient=recipient)

    def run_schedule(
        self,
        token: str,
        jobs: list[Job],
        algorithm: SchedulingAlgorithm,
        quantum: int = 2,
    ):
        self.security.require(token, "research:run", "*")
        return self.scheduler.run(jobs, algorithm, quantum)

    def run_scheduling_experiment(self, token: str, seed: int, job_count: int = 8):
        self.security.require(token, "research:run", "*")
        return self.research.run_scheduling(seed, job_count)

    def create_user(
        self,
        token: str,
        username: str,
        password: str,
        role: Role = Role.STANDARD,
    ) -> None:
        self.security.require(token, "user:create", "*")
        self.security.create_user(username, password, role)

    def grant_permission(self, token: str, username: str, action: str, resource: str) -> None:
        self.security.require(token, "permission:grant", "*")
        self.security.grant(username, action, resource)

    def audit_events(self, token: str, limit: int = 100):
        self.security.require(token, "security:audit", "*")
        return self.security.audit_events(limit)

    def inspect_system(self, token: str):
        self.security.require(token, "system:inspect", "*")
        return self.hardware.inspect()


class SystemRuntime:
    """Own connected simulation services; no service controls host processes."""

    def __init__(
        self,
        data_dir: Path,
        hardware_config: HardwareConfig = HardwareConfig(),
    ) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.hardware = HardwareManager(hardware_config)
        self.processes = ProcessManager()
        self.memory = MemoryManager(hardware_config.ram_bytes)
        self.security = SecurityManager(data_dir / "pycore-security.sqlite3")
        self.filesystem = VirtualFileSystem(data_dir / "filesystem")
        self.messages = MessageQueue()
        self.shared_memory = SharedMemory(min(hardware_config.ram_bytes, 1024 * 1024))
        self.events = EventBus()
        self.research = ResearchEngine(data_dir / "experiments.sqlite3")
        self.api = SystemAPI(
            self.security,
            self.processes,
            self.filesystem,
            self.hardware,
            self.memory,
            self.events,
            self.messages,
            self.shared_memory,
            self.research,
        )

    def create_initial_admin(self, username: str, password: str) -> None:
        """Create an admin only when no account exists; no built-in credentials."""
        if self.security.user_count:
            raise ValueError("An account already exists; refusing bootstrap admin creation.")
        self.security.create_user(username, password, Role.ADMIN)

    def close(self) -> None:
        self.filesystem.close()
        self.research.close()
        self.security.close()
