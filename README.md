# FUSE — Factory Simulation and Optimization Environment

FUSE is a local, deterministic manufacturing-flow simulator and dispatch-policy comparison tool. Model machines, jobs, ordered operations, release times, due dates, setup families, machine availability, processing alternatives, and energy consumption in JSON. Run a discrete-event simulation or compare scheduling rules against a measurable objective.

The multi-machine engine is implemented in Python 3.11+ with no third-party runtime dependencies. A small C++17 single-machine SPT reference executable is retained as a native build and scheduling smoke test; it is not a second implementation of the full simulator.

## Capabilities

- Non-preemptive, event-driven job routing across eligible machines.
- Sequential operation precedence within each job and one operation at a time per machine.
- Machine-specific processing times and machine availability offsets.
- Family-change setup time after a machine has completed its first operation.
- FIFO, shortest processing time (SPT), earliest due date (EDD), and critical-ratio dispatch rules.
- Policy search for makespan, total tardiness, weighted tardiness, or energy cost minimization.
- Multi-objective Pareto-frontier analysis across makespan, weighted tardiness, energy cost, and setup time.
- Job-level completion, flow, waiting, and tardiness detail; operation-level schedule; machine-level utilization and energy.
- Structured JSON output, input validation, deterministic tie-breaking, and automated tests.

## Quick start

Requirements: Python 3.11 or newer. No network access is needed after obtaining the source.

```bash
python -m pip install .
fuse validate --config examples/factory.json
fuse simulate --config examples/factory.json --policy spt
fuse optimize --config examples/factory.json --objective makespan
fuse pareto --config examples/factory.json --objectives makespan weighted_tardiness energy_cost
fuse simulate --config examples/factory.json --output results/run.json
fuse verify --config examples/factory.json --result results/run.json
```

From a source checkout, `python main.py ...` and `python -m fuse ...` are equivalent alternatives to the installed `fuse` command.

### Example output workflow

```bash
fuse simulate --config examples/factory.json --policy edd --output results/edd.json
fuse optimize --config examples/factory.json --objective weighted_tardiness --output results/best-policy.json
```

The output path is created when needed. FUSE writes to a temporary file and atomically replaces the destination after the JSON payload is complete.

## CLI reference

```text
fuse --version
fuse validate --config SCENARIO.json [--output FILE] [--compact]
fuse simulate --config SCENARIO.json [--policy fifo|spt|edd|critical_ratio] [--output FILE] [--compact]
fuse optimize --config SCENARIO.json [--objective makespan|total_tardiness|weighted_tardiness|energy_cost] [--policies POLICY ...] [--output FILE] [--compact]
fuse pareto --config SCENARIO.json [--objectives makespan weighted_tardiness energy_cost total_setup_time] [--policies POLICY ...] [--output FILE] [--compact]
fuse verify --config SCENARIO.json --result RESULT.json [--output FILE] [--compact]
```

- `validate` checks the scenario and reports machine, job, and operation counts.
- `simulate` runs one dispatch rule. The default is `spt`.
- `optimize` evaluates each selected dispatch rule and returns the best result plus a candidate scoreboard. The default is to minimize makespan across all four rules.
- `pareto` reports non-dominated dispatch rules across selected metrics. It compares built-in heuristics, not every possible schedule.
- `verify` independently checks a result for complete operations, valid machine assignments, processing and setup durations, job precedence, machine exclusivity, and reported completion metrics. It returns exit code `3` when schedule violations are found.
- Invalid input or an operational error is written to standard error and returns exit code `2`. Successful commands return `0`.
- Set `FUSE_LOG_LEVEL=DEBUG`, `INFO`, `WARNING`, or `ERROR` to control diagnostic logging. The default is `WARNING`.

## Scenario configuration

See [`examples/factory.json`](examples/factory.json) for a complete working scenario.

```json
{
  "energy_price_per_kwh": 0.12,
  "machines": [
    {"id": "M1", "name": "CNC cell", "power_kw": 7.5, "available_from": 0.0}
  ],
  "jobs": [
    {
      "id": "ORDER-1",
      "release_time": 0.0,
      "due_time": 8.0,
      "weight": 2.0,
      "operations": [
        {
          "id": "cut",
          "family": "aluminium",
          "setup_time": 0.25,
          "processing_times": {"M1": 2.0}
        }
      ]
    }
  ]
}
```

### Fields and validation

| Field | Required | Meaning |
|---|---:|---|
| `machines` | Yes | Non-empty array of unique machine IDs. |
| `machines[].id` | Yes | Stable machine identifier. |
| `machines[].name` | No | Human-readable machine name; defaults to the ID. |
| `machines[].power_kw` | No | Machine power draw in kW; defaults to `0`. |
| `machines[].available_from` | No | Earliest time the machine can start; defaults to `0` hours. |
| `jobs` | Yes | Non-empty array of unique job IDs. |
| `jobs[].release_time` | No | Earliest time the job enters the ready queue; defaults to `0`. |
| `jobs[].due_time` | No | Due time in hours; omit or use `null` for no due date. |
| `jobs[].weight` | No | Positive tardiness weight; defaults to `1`. |
| `jobs[].operations` | Yes | Non-empty, ordered sequence of operations. |
| `operations[].id` | No | Operation identifier; defaults to `OP1`, `OP2`, etc. |
| `operations[].processing_times` | Yes | Map of eligible machine IDs to positive processing durations in hours. |
| `operations[].family` | No | Setup family; defaults to `default`. |
| `operations[].setup_time` | No | Setup duration applied when the machine changes family; defaults to `0`. |
| `energy_price_per_kwh` | No | Cost per kWh in the scenario's chosen currency; defaults to `0.15`. |

Unknown fields, duplicate IDs, unknown machine references, non-finite values, invalid durations, and due dates earlier than a job's release are rejected. All time values use hours. A machine is eligible for an operation only when its ID is present in that operation's `processing_times` map.

## Dispatch and optimization

FUSE evaluates four deterministic dispatch rules:

- **FIFO:** oldest ready operation first, with stable ID tie-breaking.
- **SPT:** shortest processing duration on the candidate machine first.
- **EDD:** earliest due date first; jobs without due dates sort after dated jobs.
- **Critical ratio:** lowest `(due time − current time) / remaining processing time` first; jobs without due dates sort after dated jobs.

`optimize` is a transparent enumeration of the selected dispatch rules, not an exact optimizer or a proof of global optimality. It chooses the lowest objective value, then the lowest makespan, then policy name for deterministic ties.

## Metrics

Simulation output includes:

- **Makespan:** final job completion time measured from time zero.
- **Throughput:** completed jobs per simulated hour.
- **Flow time:** job completion minus release time; summary includes the average.
- **Waiting time:** time a job's next operation spends ready but not processing.
- **Average WIP:** total job flow time divided by makespan.
- **Utilization:** machine busy time divided by time available through makespan; system utilization aggregates the same quantities across machines.
- **Tardiness:** `max(0, completion − due date)`; summary includes total and job-weighted tardiness.
- **Energy:** machine `power_kw × busy hours`, including setup duration, reported in kWh. Energy cost uses `energy_price_per_kwh`.

The model assumes machines draw their configured power during both processing and setup, use no power while idle, and have no stochastic failures, calendars, labor constraints, buffers, or transport delays. Setup time is applied only after a machine has completed an earlier operation and the next operation's family differs. These assumptions should be reviewed before using output for plant commitments or financial forecasts.

## Architecture

```text
Scenario JSON
    │
    ▼
fuse.models      Input parsing, strict validation, immutable domain models
    │
    ▼
fuse.simulator   Event queue, dispatch, precedence, setup, machine state
    │
    ├────────────► Schedule + job/machine/plant metrics
    │
    ▼
fuse.optimizer   Dispatch-rule enumeration and objective ranking
    │
    ▼
fuse.cli         Validation, simulation, optimization, JSON output
```

- `fuse/models.py`: domain objects and scenario validation.
- `fuse/simulator.py`: deterministic discrete-event engine.
- `fuse/optimizer.py`: dispatch-rule search and ranking.
- `fuse/cli.py`: operator-facing CLI and atomic JSON file output.
- `main.cpp`: C++17 static SPT reference benchmark.
- `tests/`: configuration, simulation, optimization, and CLI tests.

## Development and tests

Python tests use only the standard library:

```bash
python -m unittest discover -s tests -v
python -m compileall -q fuse tests main.py
```

Build and test the native C++17 reference:

```bash
cmake -S . -B build
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

GitHub Actions runs Python 3.11, 3.12, and 3.13 checks plus the native CMake/CTest job on pushes and pull requests targeting `main`.

## Deployment and operations

FUSE is a local CLI/library. There is no web server, database, hosted service, or deployment target in the initial repository, so no cloud deployment is configured and no service credentials are required. For an operational workstation, install the built package in a controlled Python environment, keep scenario files in an access-controlled location, and write results to an approved output directory.

Copy `.env.example` to `.env` only when an environment-specific log level is needed. `.env` is intentionally ignored by Git; the application reads `FUSE_LOG_LEVEL` from the process environment and does not automatically parse dotenv files.

## Troubleshooting

- **`fuse: command not found`:** activate the environment where `python -m pip install .` was run, or use `python -m fuse`.
- **Configuration error:** check that the file is valid UTF-8 JSON, required arrays are non-empty, IDs are unique, and every processing-time machine ID exists.
- **An operation never starts:** ensure each operation lists at least one existing machine and that machine availability/release times are valid.
- **Unexpected setup duration:** setup is charged only when a machine changes from its previous completed operation family; the first operation on each machine has no setup charge.
- **Unexpected energy values:** time is in hours and power is in kW; setup time is included in energy, idle time is excluded.
- **CMake cannot find a compiler:** install a C++17-compatible compiler and CMake 3.20 or newer; the Python simulation does not require CMake.
- **Offline package installation:** when the setuptools build backend is already installed, `python -m pip install --no-build-isolation --no-deps .` avoids a network build-dependency lookup.

## Project governance

See [`CONTRIBUTING.md`](CONTRIBUTING.md), [`SECURITY.md`](SECURITY.md), [`PLAN.md`](PLAN.md), [`PROGRESS.md`](PROGRESS.md), and [`CHANGELOG.md`](CHANGELOG.md). No license file existed in the source repository, so this work does not add or change a license.


## Browser operations dashboard

FUSE includes a dependency-free browser dashboard backed by the same simulation engine as the CLI. Start it locally:

```bash
fuse serve
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). The service binds to loopback by default. Keep this default unless a trusted authentication and network boundary protects it; the dashboard is not designed as an unauthenticated public service.

The dashboard provides scenario editing and validation, a machine-level Gantt schedule, completion and utilization KPIs, machine utilization, job tardiness, dispatch-policy comparison, Pareto-efficient policy trade-offs, and downloadable JSON results. The local API includes `GET /api/health`, `GET /api/example`, `POST /api/validate`, `POST /api/simulate`, and `POST /api/optimize`, `POST /api/pareto`, and `POST /api/verify`.

The server uses Python's standard library only, limits request bodies, constrains static-file paths, returns JSON errors, and applies restrictive browser security headers. Dashboard assets and the example scenario are included in built distributions.
