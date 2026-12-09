# PyCore OS Foundation Architecture

## Purpose and boundary

The Python application is a safe, user-space simulator for operating-system
research. It is separate from any future low-level kernel work and does not
interact with bootloaders or host hardware.

## Foundation components

- **CLI (`pycore.__main__`)** parses startup arguments and reports expected
  application errors.
- **Bootstrap manager (`pycore.bootstrap`)** loads configuration, configures
  logging, and starts or stops the system lifecycle.
- **Configuration manager (`pycore.config`)** loads validated TOML settings
  into an immutable `SystemConfig`; omitted configuration uses defaults.
- **Logging setup (`pycore.logging_config`)** configures the `pycore` logger
  without adding duplicate handlers on repeated initialization.
- **Lifecycle manager (`pycore.lifecycle`)** enforces the explicit startup and
  shutdown state transitions.
- **Errors (`pycore.errors`)** provides typed application exceptions for
  configuration and lifecycle failures.

## Lifecycle

The initial lifecycle is:

`NEW -> STARTING -> RUNNING -> STOPPING -> STOPPED`

Invalid transitions raise `LifecycleError`. The CLI starts and cleanly stops
the foundation; later milestones can attach system services to these boundaries.

## Configuration

Configuration is optional. When provided, it uses TOML:

```toml
[system]
name = "PyCore OS"
data_dir = "data"

[logging]
level = "INFO"
```

Only the documented keys are accepted. Invalid TOML, unknown keys, and invalid
values raise `ConfigurationError` instead of silently falling back to defaults.

## System modules

PyCore OS is composed of isolated user-space services:

- **Hardware (`pycore.hardware`)** models CPU, RAM, clock, storage, devices,
  and resource limits.
- **Processes (`pycore.processes`)** implements process-control blocks and
  deterministic lifecycle transitions.
- **Scheduling (`pycore.scheduling`)** implements FCFS, SJF, round robin,
  priority, and shortest remaining time simulation.
- **Memory (`pycore.memory`)** implements partition allocation, paging,
  page tables, and FIFO/LRU/optimal replacement.
- **Virtual file system (`pycore.vfs`)** provides an isolated persistent
  virtual volume beneath the configured data directory.
- **Security (`pycore.security`)** provides password hashing, sessions, roles,
  ACL checks, and audit events.
- **IPC (`pycore.ipc`)** provides message queues, shared memory, events, and
  synchronization primitives.
- **Desktop (`pycore.desktop`)** provides the optional PySide6 spatial workspace.
- **Research (`pycore.research`)** provides seeded experiments, SQLite history,
  JSON/CSV exports, SVG charts, and Markdown reports.
- **System runtime (`pycore.system`)** composes services behind an authorized API.

All simulation state is separate from host processes and host hardware. The
CLI, desktop, and research engine communicate through the simulator modules;
none of them modify Windows boot configuration or system files.

## Integration boundary

`SystemRuntime` owns the process, hardware, memory, VFS, security, IPC, event,
and research services. `SystemAPI` verifies security sessions and permissions
before exposing operations. Allocation failures roll back both process and
virtual hardware state.
