"""Virtual hardware configuration and state inspection."""

from dataclasses import dataclass

from pycore.hardware.devices import Device, DeviceRegistry
from pycore.hardware.resources import VirtualCPU, VirtualRAM, VirtualStorage


@dataclass(frozen=True)
class HardwareConfig:
    cpu_cores: int = 2
    cpu_frequency_mhz: int = 2400
    ram_bytes: int = 64 * 1024 * 1024
    storage_blocks: int = 4096
    storage_block_size: int = 4096


class VirtualClock:
    """A monotonic logical clock driven only by explicit simulated ticks."""

    def __init__(self) -> None:
        self._ticks = 0

    @property
    def ticks(self) -> int:
        return self._ticks

    def advance(self, ticks: int = 1) -> int:
        if ticks < 1:
            raise ValueError("Clock advance must be positive.")
        self._ticks += ticks
        return self._ticks


class HardwareManager:
    """Aggregate and inspect the configurable virtual hardware model."""

    def __init__(self, config: HardwareConfig = HardwareConfig()) -> None:
        self.cpu = VirtualCPU(config.cpu_cores, config.cpu_frequency_mhz)
        self.ram = VirtualRAM(config.ram_bytes)
        self.storage = VirtualStorage(config.storage_blocks, config.storage_block_size)
        self.clock = VirtualClock()
        self.devices = DeviceRegistry()
        self.devices.register(Device("virtual-console", "input-output"))

    def inspect(self) -> dict[str, object]:
        return {
            "cpu": {
                "cores": self.cpu.core_count,
                "frequency_mhz": self.cpu.frequency_mhz,
                "cycles": self.cpu.cycles,
            },
            "ram": self.ram.inspect(),
            "storage": self.storage.inspect(),
            "clock_ticks": self.clock.ticks,
            "devices": tuple(
                {"name": device.name, "kind": device.kind, "online": device.online}
                for device in self.devices.inspect()
            ),
        }
