import pytest

from pycore.scheduling import Job, Scheduler, SchedulingAlgorithm


@pytest.mark.parametrize("algorithm", list(SchedulingAlgorithm))
def test_scheduler_completes_every_job_with_metrics(algorithm) -> None:
    jobs = [Job("a", 5), Job("b", 2), Job("c", 1)]
    result = Scheduler().run(jobs, algorithm, quantum=2)

    assert {metric.process_id for metric in result.metrics} == {"a", "b", "c"}
    assert all(metric.turnaround_ticks >= 0 for metric in result.metrics)
    assert result.busy_ticks == 8
    assert result.elapsed_ticks >= result.busy_ticks
    assert 0 < result.cpu_utilization <= 1


def test_round_robin_has_expected_interleaving_and_validates_quantum() -> None:
    result = Scheduler().run(
        [Job("a", 3), Job("b", 2)],
        SchedulingAlgorithm.ROUND_ROBIN,
        quantum=1,
    )
    assert [segment.process_id for segment in result.gantt] == ["a", "b", "a", "b", "a"]
    with pytest.raises(ValueError, match="quantum"):
        Scheduler().run([Job("a", 1)], SchedulingAlgorithm.ROUND_ROBIN, quantum=0)


def test_scheduler_rejects_duplicate_process_ids() -> None:
    with pytest.raises(ValueError, match="unique"):
        Scheduler().run([Job("same", 1), Job("same", 2)], SchedulingAlgorithm.FCFS)
