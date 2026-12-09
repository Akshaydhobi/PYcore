import pytest

from pycore.hardware.models import HardwareConfig, HardwareManager
from pycore.hardware.resources import ResourceError, VirtualRAM, VirtualStorage


def test_virtual_resources_track_and_enforce_capacity() -> None:
    ram = VirtualRAM(1024)
    ram.allocate("task-1", 512)
    assert ram.available_bytes == 512
    with pytest.raises(ResourceError, match="Insufficient"):
        ram.allocate("task-2", 513)
    assert ram.release("task-1") == 512
    assert ram.available_bytes == 1024

    storage = VirtualStorage(8, block_size=128)
    storage.allocate("file-1", 5)
    assert storage.inspect()["available_blocks"] == 3


def test_hardware_inspection_reports_virtual_only_state() -> None:
    hardware = HardwareManager(HardwareConfig(cpu_cores=4, ram_bytes=8192))
    hardware.clock.advance(3)
    hardware.cpu.execute(240)

    state = hardware.inspect()
    assert state["cpu"]["cores"] == 4
    assert state["cpu"]["cycles"] == 240
    assert state["clock_ticks"] == 3
    assert state["ram"]["capacity_bytes"] == 8192
