"""Seeded experiment execution, persistent results, exports, and SVG graphs."""

from __future__ import annotations

import csv
import json
import random
import sqlite3
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from pycore.memory import PageReplacement, simulate_pages
from pycore.scheduling import Job, ScheduleResult, Scheduler, SchedulingAlgorithm


@dataclass(frozen=True)
class ExperimentRecord:
    experiment_id: str
    experiment_type: str
    seed: int
    created_at: float
    results: dict[str, object]


class ResearchEngine:
    """Run reproducible simulations; all reported values are simulator outputs."""

    def __init__(self, database_path: Path) -> None:
        database_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(database_path))
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS experiments (
                experiment_id TEXT PRIMARY KEY,
                experiment_type TEXT NOT NULL,
                seed INTEGER NOT NULL,
                created_at REAL NOT NULL,
                results_json TEXT NOT NULL
            )
            """
        )
        self._db.commit()
        self._scheduler = Scheduler()

    def run_scheduling(self, seed: int, job_count: int = 8) -> ExperimentRecord:
        if job_count < 1:
            raise ValueError("Job count must be positive.")
        randomizer = random.Random(seed)
        jobs = tuple(
            Job(f"p{index + 1}", randomizer.randint(1, 12), priority=randomizer.randint(1, 5))
            for index in range(job_count)
        )
        results = {
            algorithm.value: self._schedule_to_dict(
                self._scheduler.run(jobs, algorithm)
            )
            for algorithm in SchedulingAlgorithm
        }
        return self._store("cpu_scheduling", seed, {"jobs": [asdict(job) for job in jobs], "algorithms": results})

    def run_memory(self, seed: int, reference_count: int = 100, frame_count: int = 4) -> ExperimentRecord:
        if reference_count < 1 or frame_count < 1:
            raise ValueError("Reference and frame counts must be positive.")
        randomizer = random.Random(seed)
        references = [randomizer.randrange(max(frame_count + 1, 2)) for _ in range(reference_count)]
        results = {
            algorithm.value: {
                "page_faults": simulation.page_faults,
                "references": simulation.references,
                "fault_rate": simulation.fault_rate,
                "final_frames": simulation.final_frames,
            }
            for algorithm in PageReplacement
            for simulation in [simulate_pages(references, frame_count, algorithm)]
        }
        return self._store(
            "memory_page_replacement",
            seed,
            {"references": references, "frame_count": frame_count, "algorithms": results},
        )

    def run_storage(self, seed: int, file_count: int = 20, block_size: int = 4096) -> ExperimentRecord:
        if file_count < 1 or block_size < 64:
            raise ValueError("File count must be positive and block size at least 64 bytes.")
        randomizer = random.Random(seed)
        sizes = [randomizer.randint(1, block_size * 8) for _ in range(file_count)]
        pointer_bytes = 8
        index_entries = block_size // pointer_bytes
        results = {
            "contiguous": {
                "data_blocks": sum((size + block_size - 1) // block_size for size in sizes),
                "metadata_blocks": 0,
            },
            "linked": {
                "data_blocks": sum(
                    (size + (block_size - pointer_bytes) - 1) // (block_size - pointer_bytes)
                    for size in sizes
                ),
                "metadata_blocks": 0,
            },
            "indexed": {
                "data_blocks": sum((size + block_size - 1) // block_size for size in sizes),
                "metadata_blocks": sum(
                    max(1, ((size + block_size - 1) // block_size + index_entries - 1) // index_entries)
                    for size in sizes
                ),
            },
        }
        for result in results.values():
            result["total_blocks"] = result["data_blocks"] + result["metadata_blocks"]
            result["allocated_bytes"] = result["total_blocks"] * block_size
        return self._store(
            "storage_allocation",
            seed,
            {
                "file_sizes_bytes": sizes,
                "block_size_bytes": block_size,
                "model_assumptions": {
                    "linked_pointer_bytes_per_block": pointer_bytes,
                    "indexed_entries_per_index_block": index_entries,
                    "contiguous_fragmentation": "not modeled by this capacity-only comparison",
                },
                "algorithms": results,
            },
        )

    def run_ipc(self, seed: int, message_count: int = 100) -> ExperimentRecord:
        """Compare modelled IPC operation units; this is not a host timing benchmark."""
        if message_count < 1:
            raise ValueError("Message count must be positive.")
        randomizer = random.Random(seed)
        sizes = [randomizer.choice((16, 64, 256, 1024, 4096)) for _ in range(message_count)]
        message_cost = 10
        byte_cost = 1
        total_bytes = sum(sizes)
        results = {
            "message_queue": {
                "operations": message_count,
                "payload_bytes": total_bytes,
                "simulated_cost_units": message_count * message_cost + total_bytes * byte_cost,
            },
            "shared_memory": {
                "operations": message_count,
                "payload_bytes": total_bytes,
                "simulated_cost_units": message_count * 2 + total_bytes * byte_cost,
            },
            "event_signal": {
                "operations": message_count,
                "payload_bytes": 0,
                "simulated_cost_units": message_count * 3,
            },
        }
        return self._store(
            "ipc_model",
            seed,
            {
                "message_sizes_bytes": sizes,
                "model_assumptions": {
                    "queue_fixed_cost_units_per_message": message_cost,
                    "payload_cost_units_per_byte": byte_cost,
                    "shared_memory_fixed_cost_units_per_operation": 2,
                    "event_fixed_cost_units_per_signal": 3,
                    "timing_source": "deterministic model; no host timing measured",
                },
                "methods": results,
            },
        )

    def history(self, limit: int = 50) -> tuple[ExperimentRecord, ...]:
        if limit < 1:
            raise ValueError("History limit must be positive.")
        rows = self._db.execute(
            "SELECT experiment_id, experiment_type, seed, created_at, results_json "
            "FROM experiments ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return tuple(
            ExperimentRecord(row[0], row[1], row[2], row[3], json.loads(row[4]))
            for row in rows
        )

    def export_json(self, experiment_id: str, destination: Path) -> None:
        record = self._get(experiment_id)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(asdict(record), indent=2, sort_keys=True), encoding="utf-8"
        )

    def export_csv(self, experiment_id: str, destination: Path) -> None:
        record = self._get(experiment_id)
        destination.parent.mkdir(parents=True, exist_ok=True)
        algorithms = record.results.get("algorithms", record.results.get("methods"))
        if not isinstance(algorithms, dict):
            raise ValueError("Experiment result has no comparison data.")
        with destination.open("w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(["experiment_id", "experiment_type", "seed", "algorithm", "metrics"])
            for algorithm, result in algorithms.items():
                writer.writerow(
                    [record.experiment_id, record.experiment_type, record.seed, algorithm, json.dumps(result, sort_keys=True)]
                )

    def generate_svg(self, experiment_id: str, destination: Path) -> None:
        """Generate a dependency-free comparison chart from actual run results."""
        record = self._get(experiment_id)
        algorithms = record.results.get("algorithms", record.results.get("methods"))
        if not isinstance(algorithms, dict) or not algorithms:
            raise ValueError("Experiment result has no algorithm comparison data.")
        metric = {
            "cpu_scheduling": "average_waiting_ticks",
            "memory_page_replacement": "page_faults",
            "storage_allocation": "total_blocks",
            "ipc_model": "simulated_cost_units",
        }[record.experiment_type]
        values = {}
        for name, result in algorithms.items():
            if not isinstance(result, dict):
                continue
            value = result.get(metric)
            if value is None and metric == "average_waiting_ticks" and "metrics" in result:
                metrics = result["metrics"]
                value = (
                    sum(item["waiting_ticks"] for item in metrics) / len(metrics)
                    if metrics
                    else 0
                )
            values[name] = float(value or 0)
        if not values:
            raise ValueError(f"No {metric} values available in experiment result.")
        width, row_height = 720, 42
        height = 100 + len(values) * row_height
        max_value = max(values.values(), default=1) or 1
        bars = []
        for index, (name, value) in enumerate(values.items()):
            y = 55 + index * row_height
            bar_width = value / max_value * 430
            bars.append(
                f'<text x="20" y="{y + 18}" font-size="14">{name}</text>'
                f'<rect x="190" y="{y}" width="{bar_width:.2f}" height="25" fill="#40d9c2"/>'
                f'<text x="{200 + bar_width:.2f}" y="{y + 18}" font-size="13">{value:.2f}</text>'
            )
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}"><rect width="100%" height="100%" fill="#101a2d"/>'
            f'<text x="20" y="30" fill="#f3f6ff" font-size="18">'
            f'{record.experiment_type} — {metric}</text>'
            + "".join(bars)
            + "</svg>"
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(svg, encoding="utf-8")

    def generate_report(self, experiment_ids: list[str], destination: Path) -> None:
        """Write a report from stored records and explicit methods, without invented data."""
        if not experiment_ids:
            raise ValueError("At least one experiment id is required.")
        records = [self._get(experiment_id) for experiment_id in experiment_ids]
        lines = [
            "# PyCore OS Experiment Report",
            "",
            "All reported values below are outputs from the PyCore OS simulator. "
            "They are not host-system measurements.",
            "",
            "| Experiment | Type | Seed | Results |",
            "|---|---|---:|---|",
        ]
        for record in records:
            summary = record.results.get("algorithms", record.results.get("methods", {}))
            summary_text = json.dumps(summary, sort_keys=True).replace("|", "\\|")
            lines.append(
                f"| `{record.experiment_id}` | {record.experiment_type} | "
                f"{record.seed} | `{summary_text}` |"
            )
        lines.extend(
            [
                "",
                "## Reproducibility",
                "",
                "Each experiment stores its workload seed and full generated workload. "
                "Algorithm comparisons in a record use that identical workload.",
                "IPC values are deterministic model cost units, not elapsed time. "
                "Storage allocation counts use the block-size and pointer/index assumptions "
                "saved with the experiment.",
                "",
            ]
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text("\n".join(lines), encoding="utf-8")

    def close(self) -> None:
        self._db.close()

    def _store(self, experiment_type: str, seed: int, results: dict[str, object]) -> ExperimentRecord:
        record = ExperimentRecord(
            str(uuid.uuid4()), experiment_type, seed, time.time(), results
        )
        self._db.execute(
            "INSERT INTO experiments VALUES (?, ?, ?, ?, ?)",
            (
                record.experiment_id,
                record.experiment_type,
                record.seed,
                record.created_at,
                json.dumps(record.results, sort_keys=True),
            ),
        )
        self._db.commit()
        return record

    def _get(self, experiment_id: str) -> ExperimentRecord:
        row = self._db.execute(
            "SELECT experiment_id, experiment_type, seed, created_at, results_json "
            "FROM experiments WHERE experiment_id = ?",
            (experiment_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"Unknown experiment: {experiment_id}")
        return ExperimentRecord(row[0], row[1], row[2], row[3], json.loads(row[4]))

    @staticmethod
    def _schedule_to_dict(result: ScheduleResult) -> dict[str, object]:
        return {
            "elapsed_ticks": result.elapsed_ticks,
            "busy_ticks": result.busy_ticks,
            "cpu_utilization": result.cpu_utilization,
            "throughput": result.throughput,
            "average_waiting_ticks": (
                sum(item.waiting_ticks for item in result.metrics) / len(result.metrics)
                if result.metrics
                else 0
            ),
            "metrics": [asdict(item) for item in result.metrics],
            "gantt": [asdict(item) for item in result.gantt],
        }
