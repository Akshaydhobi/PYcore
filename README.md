# PyCore OS

PyCore OS is an experimental, user-space operating-system simulator. It is a
research platform, not a kernel, and does not modify or replace the host
operating system.

## Development

PyCore OS targets Python 3.13 or later. Set up a virtual environment and install
the development dependencies:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

Run the application and tests:

```powershell
python -m pycore
python -m pytest
```

Run the spatial desktop:

```powershell
python -m pycore --desktop
```

The desktop dependency is optional:

```powershell
python -m pip install -e ".[desktop]"
```

Run a reproducible research experiment:

```powershell
python -m pycore --research scheduling --seed 13 --output-dir data/reports
python -m pycore --research memory --seed 13 --output-dir data/reports
python -m pycore --research storage --seed 13 --output-dir data/reports
python -m pycore --research ipc --seed 13 --output-dir data/reports
```

An optional TOML configuration file can be passed with `--config`:

```powershell
python -m pycore --config pycore.toml
```

See [docs/architecture.md](docs/architecture.md) for the foundation design and
configuration format.
