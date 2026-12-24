# Changelog

## 1.0.0 — 2026-12-24

- Replaced the initialization-only scaffold with a validated factory scenario model and discrete-event multi-machine simulator.
- Added FIFO, shortest-processing-time, earliest-due-date, and critical-ratio dispatch policies.
- Added policy comparison for makespan, total tardiness, weighted tardiness, and energy cost objectives.
- Added throughput, flow time, waiting time, WIP, utilization, setup, tardiness, energy, and energy-cost metrics.
- Added JSON CLI commands for validation, simulation, and optimization, plus an automotive-style example scenario.
- Added Python unit/CLI tests, C++17 reference scheduler smoke test, GitHub Actions CI, and complete operating documentation.
