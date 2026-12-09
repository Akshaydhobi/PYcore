"""Virtual CPU, memory, and block storage resources."""

from dataclasses import dataclass, field

from pycore.errors import PyCoreError


class ResourceError(PyCoreError):
    """Raised when simulated resource limits or ownership are violated."""


@dataclass
class VirtualCPU:
    """A counter-based CPU model; it does not execute host instructions."""

    core_count: int = 2
    frequency_mhz: int = 2400
    cycles: int = 0

    def __post_init__(self) -> None:
        if self.core_count < 1 or self.frequency_mhz < 1:
            raise ValueError("CPU core count and frequency must be positive.")

    def execute(self, cycles: int) -> None:
        if cycles < 0:
            raise ValueError("Cycle count cannot be negative.")
        self.cycles += cycles


@dataclass
class VirtualRAM:
    """Bounded simulated RAM with explicit allocation ownership."""

    capacity_bytes: int
    _allocations: dict[str, int] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        if self.capacity_bytes < 1:
            raise ValueError("RAM capacity must be positive.")

    @property
    def allocated_bytes(self) -> int:
        return sum(self._allocations.values())

    @property
    def available_bytes(self) -> int:
        return self.capacity_bytes - self.allocated_bytes

    def allocate(self, owner: str, size_bytes: int) -> None:
        if not owner or size_bytes < 1:
            raise ValueError("Owner must be non-empty and allocation size positive.")
        if owner in self._allocations:
            raise ResourceError(f"Owner already has a RAM allocation: {owner}")
        if size_bytes > self.available_bytes:
            raise ResourceError("Insufficient virtual RAM.")
        self._allocations[owner] = size_bytes

    def release(self, owner: str) -> int:
        try:
            return self._allocations.pop(owner)
        except KeyError as error:
            raise ResourceError(f"No RAM allocation for owner: {owner}") from error

    def inspect(self) -> dict[str, int]:
        return {
            "capacity_bytes": self.capacity_bytes,
            "allocated_bytes": self.allocated_bytes,
            "available_bytes": self.available_bytes,
            "allocation_count": len(self._allocations),
        }


@dataclass
class VirtualStorage:
    """A block-count model of virtual storage capacity and allocation."""

    block_count: int
    block_size: int = 4096
    _allocations: dict[str, int] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        if self.block_count < 1 or self.block_size < 1:
            raise ValueError("Storage capacity and block size must be positive.")

    @property
    def allocated_blocks(self) -> int:
        return sum(self._allocations.values())

    @property
    def available_blocks(self) -> int:
        return self.block_count - self.allocated_blocks

    def allocate(self, owner: str, blocks: int) -> None:
        if not owner or blocks < 1:
            raise ValueError("Owner and positive block count are required.")
        if owner in self._allocations:
            raise ResourceError(f"Owner already has storage blocks: {owner}")
        if blocks > self.available_blocks:
            raise ResourceError("Insufficient virtual storage blocks.")
        self._allocations[owner] = blocks

    def release(self, owner: str) -> int:
        try:
            return self._allocations.pop(owner)
        except KeyError as error:
            raise ResourceError(f"No storage allocation for owner: {owner}") from error

    def inspect(self) -> dict[str, int]:
        return {
            "block_count": self.block_count,
            "block_size": self.block_size,
            "allocated_blocks": self.allocated_blocks,
            "available_blocks": self.available_blocks,
        }
