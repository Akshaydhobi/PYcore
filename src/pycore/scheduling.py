"""Reproducible CPU scheduling simulations and metrics."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum


class SchedulingAlgorithm(str, Enum):
    FCFS = "fcfs"
    SJF = "sjf"
    ROUND_ROBIN = "round_robin"
    PRIORITY = "priority"
    SRTF = "srtf"


@dataclass(frozen=True)
class Job:
    process_id: str
    burst_ticks: int
    arrival_tick: int = 0
    priority: int = 0

    def __post_init__(self) -> None:
        if not self.process_id or self.burst_ticks < 1 or self.arrival_tick < 0:
            raise ValueError("Jobs require an id, positive burst, and non-negative arrival.")


@dataclass(frozen=True)
class ScheduleSegment:
    process_id: str
    start_tick: int
    end_tick: int


@dataclass(frozen=True)
class JobMetrics:
    process_id: str
    waiting_ticks: int
    turnaround_ticks: int
    response_ticks: int


@dataclass(frozen=True)
class ScheduleResult:
    algorithm: SchedulingAlgorithm
    gantt: tuple[ScheduleSegment, ...]
    metrics: tuple[JobMetrics, ...]
    elapsed_ticks: int
    busy_ticks: int

    @property
    def throughput(self) -> float:
        return len(self.metrics) / self.elapsed_ticks if self.elapsed_ticks else 0.0

    @property
    def cpu_utilization(self) -> float:
        return self.busy_ticks / self.elapsed_ticks if self.elapsed_ticks else 0.0


class Scheduler:
    """Run FCFS, SJF, RR, priority, or SRTF on an identical input workload."""

    def run(
        self,
        jobs: list[Job] | tuple[Job, ...],
        algorithm: SchedulingAlgorithm,
        quantum: int = 2,
    ) -> ScheduleResult:
        jobs = tuple(jobs)
        if not jobs:
            return ScheduleResult(algorithm, (), (), 0, 0)
        if len({job.process_id for job in jobs}) != len(jobs):
            raise ValueError("Workload process ids must be unique.")
        if algorithm is SchedulingAlgorithm.ROUND_ROBIN and quantum < 1:
            raise ValueError("Round-robin quantum must be positive.")

        remaining = {job.process_id: job.burst_ticks for job in jobs}
        first_run: dict[str, int] = {}
        completion: dict[str, int] = {}
        arrivals = sorted(jobs, key=lambda job: (job.arrival_tick, job.process_id))
        gantt: list[ScheduleSegment] = []
        time = 0

        if algorithm is SchedulingAlgorithm.FCFS:
            ready = sorted(jobs, key=lambda job: (job.arrival_tick, jobs.index(job)))
            for job in ready:
                time = max(time, job.arrival_tick)
                first_run.setdefault(job.process_id, time)
                gantt.append(ScheduleSegment(job.process_id, time, time + job.burst_ticks))
                time += job.burst_ticks
                completion[job.process_id] = time
        elif algorithm in {SchedulingAlgorithm.SJF, SchedulingAlgorithm.PRIORITY}:
            waiting = list(jobs)
            while waiting:
                available = [job for job in waiting if job.arrival_tick <= time]
                if not available:
                    time = min(job.arrival_tick for job in waiting)
                    continue
                key = (
                    (lambda job: (job.burst_ticks, job.arrival_tick, job.process_id))
                    if algorithm is SchedulingAlgorithm.SJF
                    else (lambda job: (job.priority, job.arrival_tick, job.process_id))
                )
                job = min(available, key=key)
                waiting.remove(job)
                first_run[job.process_id] = time
                gantt.append(ScheduleSegment(job.process_id, time, time + job.burst_ticks))
                time += job.burst_ticks
                completion[job.process_id] = time
        elif algorithm is SchedulingAlgorithm.ROUND_ROBIN:
            ready_queue: deque[Job] = deque()
            pending = list(arrivals)
            while pending or ready_queue:
                while pending and pending[0].arrival_tick <= time:
                    ready_queue.append(pending.pop(0))
                if not ready_queue:
                    time = pending[0].arrival_tick
                    continue
                job = ready_queue.popleft()
                first_run.setdefault(job.process_id, time)
                duration = min(quantum, remaining[job.process_id])
                gantt.append(ScheduleSegment(job.process_id, time, time + duration))
                time += duration
                remaining[job.process_id] -= duration
                while pending and pending[0].arrival_tick <= time:
                    ready_queue.append(pending.pop(0))
                if remaining[job.process_id]:
                    ready_queue.append(job)
                else:
                    completion[job.process_id] = time
        else:
            while len(completion) < len(jobs):
                available = [
                    job
                    for job in jobs
                    if job.arrival_tick <= time and remaining[job.process_id] > 0
                ]
                if not available:
                    time = min(
                        job.arrival_tick
                        for job in jobs
                        if remaining[job.process_id] > 0
                    )
                    continue
                job = min(available, key=lambda item: (remaining[item.process_id], item.arrival_tick, item.process_id))
                first_run.setdefault(job.process_id, time)
                if gantt and gantt[-1].process_id == job.process_id and gantt[-1].end_tick == time:
                    previous = gantt.pop()
                    start = previous.start_tick
                else:
                    start = time
                time += 1
                remaining[job.process_id] -= 1
                gantt.append(ScheduleSegment(job.process_id, start, time))
                if remaining[job.process_id] == 0:
                    completion[job.process_id] = time

        metrics = tuple(
            JobMetrics(
                process_id=job.process_id,
                waiting_ticks=completion[job.process_id] - job.arrival_tick - job.burst_ticks,
                turnaround_ticks=completion[job.process_id] - job.arrival_tick,
                response_ticks=first_run[job.process_id] - job.arrival_tick,
            )
            for job in jobs
        )
        elapsed = max(completion.values()) - min(job.arrival_tick for job in jobs)
        return ScheduleResult(algorithm, tuple(gantt), metrics, elapsed, sum(job.burst_ticks for job in jobs))
