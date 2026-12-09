"""Command-line entry point for PyCore OS."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from pycore.bootstrap import BootstrapManager
from pycore.errors import PyCoreError


def main() -> int:
    """Run the PyCore OS foundation and return an exit status."""
    parser = argparse.ArgumentParser(description="Start the PyCore OS simulator.")
    parser.add_argument(
        "--config",
        type=Path,
        help="Path to an optional TOML configuration file.",
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--desktop",
        action="store_true",
        help="Launch the optional PySide6 spatial desktop.",
    )
    modes.add_argument(
        "--research",
        choices=("scheduling", "memory", "storage", "ipc"),
        help="Run a reproducible simulator experiment.",
    )
    parser.add_argument("--seed", type=int, default=13, help="Research workload seed.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Directory for experiment JSON, CSV, and SVG exports.",
    )
    arguments = parser.parse_args()

    bootstrap = BootstrapManager(config_path=arguments.config)
    started = False
    try:
        config = bootstrap.start()
        started = True
        if arguments.desktop:
            from pycore.desktop.app import run_desktop

            return run_desktop(config.data_dir)
        if arguments.research:
            from pycore.research import ResearchEngine

            output_dir = arguments.output_dir or config.data_dir / "reports"
            engine = ResearchEngine(config.data_dir / "experiments.sqlite3")
            try:
                runners = {
                    "scheduling": engine.run_scheduling,
                    "memory": engine.run_memory,
                    "storage": engine.run_storage,
                    "ipc": engine.run_ipc,
                }
                record = runners[arguments.research](arguments.seed)
                engine.export_json(record.experiment_id, output_dir / f"{record.experiment_id}.json")
                engine.export_csv(record.experiment_id, output_dir / f"{record.experiment_id}.csv")
                engine.generate_svg(record.experiment_id, output_dir / f"{record.experiment_id}.svg")
                engine.generate_report(
                    [record.experiment_id], output_dir / f"{record.experiment_id}-report.md"
                )
                logging.getLogger("pycore").info(
                    "Experiment %s saved to %s.", record.experiment_id, output_dir
                )
            finally:
                engine.close()
    except PyCoreError as error:
        logging.getLogger("pycore").error("PyCore OS startup failed: %s", error)
        return 1
    finally:
        if started:
            bootstrap.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
