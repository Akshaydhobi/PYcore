from pathlib import Path

import pytest

from pycore.security import Role, SecurityError
from pycore.system import SystemRuntime


def test_system_api_enforces_permissions_and_integrates_process_resources(
    tmp_path: Path,
) -> None:
    runtime = SystemRuntime(tmp_path / "data")
    runtime.create_initial_admin("admin", "strong admin password")
    admin = runtime.security.authenticate("admin", "strong admin password")
    process = runtime.api.create_process(admin.token, "work", 2, memory_bytes=1024)

    assert runtime.hardware.ram.allocated_bytes == 1024
    assert runtime.api.execute_process(admin.token, process.pid, 2).remaining_ticks == 0
    assert runtime.hardware.ram.allocated_bytes == 0
    assert runtime.hardware.clock.ticks == 2

    runtime.security.create_user("visitor", "strong visitor password", Role.STANDARD)
    visitor = runtime.security.authenticate("visitor", "strong visitor password")
    with pytest.raises(SecurityError, match="not permitted"):
        runtime.api.create_process(visitor.token, "unauthorized", 1)
    assert runtime.security.audit_events()[0].allowed is False
    runtime.close()


def test_process_allocation_failure_rolls_back_virtual_resources(tmp_path: Path) -> None:
    runtime = SystemRuntime(tmp_path / "data")
    runtime.create_initial_admin("admin", "strong admin password")
    session = runtime.security.authenticate("admin", "strong admin password")
    runtime.memory.allocate("reserved", runtime.memory.capacity_bytes)

    with pytest.raises(MemoryError):
        runtime.api.create_process(
            session.token,
            "oversized",
            1,
            memory_bytes=1024,
        )
    assert runtime.hardware.ram.allocated_bytes == 0
    assert runtime.memory.allocated_bytes == runtime.memory.capacity_bytes
    runtime.memory.deallocate("reserved")
    runtime.close()
