# PyCore OS User Guide

## Start the foundation

```powershell
python -m pycore
```

## Load configuration

```powershell
python -m pycore --config pycore.toml
```

Example configuration:

```toml
[system]
name = "PyCore OS"
data_dir = "data"

[logging]
level = "INFO"
```

## Open the spatial desktop

Install the optional desktop dependencies and start the workspace:

```powershell
python -m pip install -e ".[desktop]"
python -m pycore --desktop
```

On first launch, create an administrator account. Standard accounts can use
read-only resources permitted by the security policy.

## Run research

```powershell
python -m pycore --research scheduling --seed 13 --output-dir data/reports
python -m pycore --research memory --seed 13 --output-dir data/reports
python -m pycore --research storage --seed 13 --output-dir data/reports
python -m pycore --research ipc --seed 13 --output-dir data/reports
```

Research values are simulator measurements, not host-system benchmarks.
