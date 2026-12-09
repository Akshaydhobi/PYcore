"""Contiguous allocation and page replacement simulations."""

from dataclasses import dataclass
from enum import Enum


class AllocationStrategy(str, Enum):
    FIRST_FIT = "first_fit"
    BEST_FIT = "best_fit"


@dataclass
class MemoryBlock:
    start: int
    size: int
    owner: str | None = None


class MemoryManager:
    """Variable-partition allocator with fragmentation inspection."""

    def __init__(self, capacity_bytes: int) -> None:
        if capacity_bytes < 1:
            raise ValueError("Memory capacity must be positive.")
        self.capacity_bytes = capacity_bytes
        self._blocks = [MemoryBlock(0, capacity_bytes)]

    @property
    def allocated_bytes(self) -> int:
        return sum(block.size for block in self._blocks if block.owner is not None)

    def allocate(
        self, owner: str, size_bytes: int, strategy: AllocationStrategy = AllocationStrategy.FIRST_FIT
    ) -> int:
        if not owner or size_bytes < 1:
            raise ValueError("Owner and positive allocation size are required.")
        if any(block.owner == owner for block in self._blocks):
            raise ValueError(f"Owner already allocated memory: {owner}")
        candidates = [
            (index, block)
            for index, block in enumerate(self._blocks)
            if block.owner is None and block.size >= size_bytes
        ]
        if not candidates:
            raise MemoryError("No free contiguous partition can satisfy allocation.")
        index, block = (
            min(candidates, key=lambda item: item[1].size)
            if strategy is AllocationStrategy.BEST_FIT
            else candidates[0]
        )
        self._blocks[index] = MemoryBlock(block.start, size_bytes, owner)
        if block.size > size_bytes:
            self._blocks.insert(
                index + 1,
                MemoryBlock(block.start + size_bytes, block.size - size_bytes),
            )
        return block.start

    def deallocate(self, owner: str) -> None:
        for index, block in enumerate(self._blocks):
            if block.owner == owner:
                self._blocks[index] = MemoryBlock(block.start, block.size)
                self._merge_free_blocks()
                return
        raise KeyError(f"Unknown memory allocation owner: {owner}")

    def _merge_free_blocks(self) -> None:
        merged: list[MemoryBlock] = []
        for block in self._blocks:
            if merged and merged[-1].owner is None and block.owner is None:
                merged[-1].size += block.size
            else:
                merged.append(block)
        self._blocks = merged

    def inspect(self) -> dict[str, int | float]:
        free_blocks = [block.size for block in self._blocks if block.owner is None]
        free_total = sum(free_blocks)
        return {
            "capacity_bytes": self.capacity_bytes,
            "allocated_bytes": self.allocated_bytes,
            "free_bytes": free_total,
            "free_partition_count": len(free_blocks),
            "external_fragmentation_bytes": free_total - max(free_blocks, default=0),
            "utilization": self.allocated_bytes / self.capacity_bytes,
        }

    def partitions(self) -> tuple[MemoryBlock, ...]:
        return tuple(MemoryBlock(block.start, block.size, block.owner) for block in self._blocks)


class FixedPartitionManager:
    """Allocate whole fixed partitions and report internal fragmentation."""

    def __init__(self, partition_sizes: list[int] | tuple[int, ...]) -> None:
        if not partition_sizes or any(size < 1 for size in partition_sizes):
            raise ValueError("Fixed partitions must have positive sizes.")
        self._partitions = [MemoryBlock(0, size) for size in partition_sizes]
        for index in range(1, len(self._partitions)):
            previous = self._partitions[index - 1]
            self._partitions[index].start = previous.start + previous.size
        self.capacity_bytes = sum(partition_sizes)
        self._requested: dict[str, int] = {}

    def allocate(self, owner: str, requested_bytes: int) -> int:
        if not owner or requested_bytes < 1:
            raise ValueError("Owner and positive allocation size are required.")
        if owner in self._requested:
            raise ValueError(f"Owner already has memory allocation: {owner}")
        candidates = [
            partition
            for partition in self._partitions
            if partition.owner is None and partition.size >= requested_bytes
        ]
        if not candidates:
            raise MemoryError("No free fixed partition can satisfy allocation.")
        selected = min(candidates, key=lambda partition: partition.size)
        selected.owner = owner
        self._requested[owner] = requested_bytes
        return selected.start

    def deallocate(self, owner: str) -> None:
        if owner not in self._requested:
            raise KeyError(f"Unknown memory allocation owner: {owner}")
        del self._requested[owner]
        partition = next(part for part in self._partitions if part.owner == owner)
        partition.owner = None

    def inspect(self) -> dict[str, int | float]:
        allocated_partitions = [part for part in self._partitions if part.owner is not None]
        allocated = sum(part.size for part in allocated_partitions)
        requested = sum(self._requested.values())
        return {
            "capacity_bytes": self.capacity_bytes,
            "allocated_partition_bytes": allocated,
            "requested_bytes": requested,
            "internal_fragmentation_bytes": allocated - requested,
            "free_partition_count": len(self._partitions) - len(allocated_partitions),
            "utilization": requested / self.capacity_bytes,
        }


class PageTable:
    """Explicit virtual-page to physical-frame mapping."""

    def __init__(self) -> None:
        self._mapping: dict[int, int] = {}

    def map_page(self, virtual_page: int, frame: int) -> None:
        if virtual_page < 0 or frame < 0:
            raise ValueError("Page and frame numbers must be non-negative.")
        if virtual_page in self._mapping:
            raise ValueError(f"Virtual page is already mapped: {virtual_page}")
        self._mapping[virtual_page] = frame

    def translate(self, virtual_page: int) -> int:
        try:
            return self._mapping[virtual_page]
        except KeyError as error:
            raise MemoryError(f"Page fault for virtual page {virtual_page}") from error

    def unmap_page(self, virtual_page: int) -> int:
        try:
            return self._mapping.pop(virtual_page)
        except KeyError as error:
            raise MemoryError(f"Page is not mapped: {virtual_page}") from error

    def inspect(self) -> dict[int, int]:
        return dict(self._mapping)


class PageReplacement(str, Enum):
    FIFO = "fifo"
    LRU = "lru"
    OPTIMAL = "optimal"


@dataclass(frozen=True)
class PageSimulation:
    algorithm: PageReplacement
    frame_count: int
    page_faults: int
    references: int
    final_frames: tuple[int, ...]

    @property
    def fault_rate(self) -> float:
        return self.page_faults / self.references if self.references else 0.0


def simulate_pages(
    references: list[int] | tuple[int, ...],
    frame_count: int,
    algorithm: PageReplacement,
) -> PageSimulation:
    """Count page faults for FIFO, LRU, or optimal replacement."""
    if frame_count < 1:
        raise ValueError("Frame count must be positive.")
    if any(page < 0 for page in references):
        raise ValueError("Page numbers cannot be negative.")
    frames: list[int] = []
    last_used: dict[int, int] = {}
    faults = 0
    for index, page in enumerate(references):
        if page in frames:
            last_used[page] = index
            continue
        faults += 1
        if len(frames) < frame_count:
            frames.append(page)
        else:
            if algorithm is PageReplacement.FIFO:
                victim = frames.pop(0)
            elif algorithm is PageReplacement.LRU:
                victim = min(frames, key=lambda item: last_used[item])
                frames.remove(victim)
            else:
                future = references[index + 1 :]
                victim = max(
                    frames,
                    key=lambda item: future.index(item) if item in future else len(future) + 1,
                )
                frames.remove(victim)
            frames.append(page)
        last_used[page] = index
    return PageSimulation(algorithm, frame_count, faults, len(references), tuple(frames))
