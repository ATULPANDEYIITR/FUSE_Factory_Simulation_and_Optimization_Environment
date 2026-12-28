# Changelog

## 1.0.0 — 2026-12-24

- Replaced the initialization-only scaffold with a validated factory scenario model and discrete-event multi-machine simulator.
- Added FIFO, shortest-processing-time, earliest-due-date, and critical-ratio dispatch policies.
- Added policy comparison for makespan, total tardiness, weighted tardiness, and energy cost objectives.
- Added throughput, flow time, waiting time, WIP, utilization, setup, tardiness, energy, and energy-cost metrics.
- Added JSON CLI commands for validation, simulation, and optimization, plus an automotive-style example scenario.
- Added Python unit/CLI tests, C++17 reference scheduler smoke test, GitHub Actions CI, and complete operating documentation.


## [1.1.0] - 2026-12-24

### Added

- Responsive local browser operations dashboard with KPI summaries and machine-level Gantt timeline.
- Machine utilization view, job performance ledger, and scenario JSON editor with validation.
- Direct simulation, dispatch-policy comparison, and downloadable JSON results.
- Loopback-first standard-library HTTP server with request-size limits, static path constraints, and security headers.
- Packaged dashboard assets and example scenario.
- HTTP integration tests and browser JavaScript syntax validation in CI.


## [1.2.0] - 2026-12-28

### Added

- Multi-objective Pareto-frontier analysis for built-in dispatch policies.
- `fuse pareto` CLI command with selectable makespan, weighted tardiness, energy cost, and setup-time objectives.
- `POST /api/pareto` endpoint and dashboard view for non-dominated scheduling strategies.

### Fixed

- Corrected dashboard example test response unpacking.
- Reworked oversized HTTP request testing to verify early rejection without racing a large client body write.
- Enabled CI on feature branch pushes as well as the default branch.


### Schedule verification

- Added an independent schedule verifier for operation completeness, machine eligibility, processing/setup timing, precedence, machine non-overlap and completion metrics.
- Added `fuse verify` with a distinct non-zero exit code for an invalid schedule.
- Added `POST /api/verify` to the local JSON API.
