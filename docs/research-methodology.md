# PyCore OS Research Methodology

## Scope

PyCore OS research experiments measure deterministic behavior inside the
simulator. They do not measure or infer host CPU, RAM, disk, or IPC performance.

## Reproducibility

Every experiment accepts a seed and stores the seed, generated workload, result
data, and experiment type in `data/experiments.sqlite3`. The scheduling, memory,
storage, and IPC runners use deterministic Python random number generation.

## Workloads

- **CPU scheduling:** seeded jobs with generated burst and priority values.
- **Memory:** seeded page references and configurable frame count.
- **Storage:** seeded file sizes compared as contiguous, linked, and indexed
  block models.
- **IPC:** seeded message sizes compared through queue, shared-memory, and
  event cost models.

## Exports

The CLI exports JSON, CSV, SVG, and Markdown artifacts for each successful
experiment. Generated SVG charts and reports contain only stored experiment
results and documented model assumptions.
