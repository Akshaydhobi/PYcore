import pytest

from pycore.memory import (
    AllocationStrategy,
    FixedPartitionManager,
    MemoryManager,
    PageReplacement,
    PageTable,
    simulate_pages,
)


def test_variable_partitions_merge_after_release() -> None:
    memory = MemoryManager(100)
    memory.allocate("a", 30)
    memory.allocate("b", 20, AllocationStrategy.BEST_FIT)
    memory.deallocate("a")
    memory.deallocate("b")
    assert memory.inspect()["free_bytes"] == 100
    assert memory.inspect()["free_partition_count"] == 1


def test_fixed_partitions_measure_internal_fragmentation() -> None:
    memory = FixedPartitionManager([64, 128])
    memory.allocate("job", 40)
    assert memory.inspect()["internal_fragmentation_bytes"] == 24
    memory.deallocate("job")
    assert memory.inspect()["internal_fragmentation_bytes"] == 0


@pytest.mark.parametrize("algorithm", list(PageReplacement))
def test_page_replacement_counts_faults(algorithm) -> None:
    result = simulate_pages([1, 2, 1, 3, 2, 4], 3, algorithm)
    assert result.references == 6
    assert 3 <= result.page_faults <= 5


def test_page_table_maps_and_reports_faults() -> None:
    table = PageTable()
    table.map_page(4, 1)
    assert table.translate(4) == 1
    with pytest.raises(MemoryError, match="Page fault"):
        table.translate(8)
