from pathlib import Path

from pycore.research import ResearchEngine


def test_research_runs_are_reproducible_persisted_and_exportable(tmp_path: Path) -> None:
    engine = ResearchEngine(tmp_path / "experiments.sqlite3")
    first = engine.run_scheduling(seed=42, job_count=4)
    second = engine.run_scheduling(seed=42, job_count=4)
    assert first.results == second.results
    assert engine.history()[0].experiment_id == second.experiment_id

    json_path = tmp_path / "exports" / "experiment.json"
    csv_path = tmp_path / "exports" / "experiment.csv"
    svg_path = tmp_path / "exports" / "experiment.svg"
    report_path = tmp_path / "exports" / "report.md"
    engine.export_json(first.experiment_id, json_path)
    engine.export_csv(first.experiment_id, csv_path)
    engine.generate_svg(first.experiment_id, svg_path)
    engine.generate_report([first.experiment_id], report_path)
    assert '"seed": 42' in json_path.read_text(encoding="utf-8")
    assert "average_waiting_ticks" in csv_path.read_text(encoding="utf-8")
    assert "<svg" in svg_path.read_text(encoding="utf-8")
    assert first.experiment_id in report_path.read_text(encoding="utf-8")

    assert engine.run_memory(4).experiment_type == "memory_page_replacement"
    storage = engine.run_storage(4)
    ipc = engine.run_ipc(4)
    assert storage.experiment_type == "storage_allocation"
    assert ipc.experiment_type == "ipc_model"

    for record in (storage, ipc):
        csv_path = tmp_path / "exports" / f"{record.experiment_type}.csv"
        svg_path = tmp_path / "exports" / f"{record.experiment_type}.svg"
        engine.export_csv(record.experiment_id, csv_path)
        engine.generate_svg(record.experiment_id, svg_path)
        assert csv_path.read_text(encoding="utf-8")
        assert "<svg" in svg_path.read_text(encoding="utf-8")
    engine.close()
