# FUSE implementation plan

## Definition of done

- [x] Preserve the original repository state before implementation.
- [x] Implement validated factory, machine, job, and operation configuration models.
- [x] Implement deterministic, non-preemptive, event-driven multi-machine simulation.
- [x] Report flow, waiting, throughput, WIP, utilization, tardiness, setup, energy, and cost metrics.
- [x] Compare FIFO, SPT, EDD, and critical-ratio dispatch policies against selectable objectives.
- [x] Provide a documented Python CLI with safe JSON output handling.
- [x] Retain and build the existing C++17 target as a clearly scoped native SPT reference.
- [x] Add automated tests, examples, CI, and operational documentation.
- [ ] Verify the committed state using a fresh network clone and observe a passing hosted CI run.
- [ ] Create the requested backup tag and release tag when tag-creation operations are available.

## Prioritized milestones

1. **P0 — Safety and baseline:** preserve the original commit, inspect files/history, and record baseline behavior.
2. **P0 — Simulation core:** configuration validation, event queue, routing, operation precedence, machine availability, and dispatch policies.
3. **P1 — Optimization and metrics:** deterministic policy search, production metrics, energy accounting, and structured JSON output.
4. **P1 — Quality controls:** unit/CLI tests, C++17 smoke target, CI workflow, and error handling.
5. **P1 — Documentation and release readiness:** setup, examples, architecture, configuration, limitations, troubleshooting, changelog, and progress.
6. **P2 — Hosted verification:** fresh clone, remote CI completion, and release tag after all checks pass.

## Decisions and scope

- The initial repository is a five-file scaffold with no dependencies or existing UI. The product is therefore delivered as a Python 3.11+ command-line/library application, not an unrelated web service.
- Scenario time is expressed in hours. Power in kW multiplied by simulated hours yields energy in kWh.
- Simulation is deterministic and non-preemptive. Jobs follow their declared operation sequence; each operation can run only on its explicitly eligible machines.
- Optimization evaluates supported dispatch rules. It is a transparent heuristic search, not a claim of global mathematical optimality.
- The C++17 target remains a small native single-machine SPT reference and smoke test. The full multi-machine engine is the Python implementation.
- No new external runtime dependency, cloud service, credential, license, repository visibility change, or production resource is introduced.


## Dashboard milestone

- [x] Provide local operator UI over the simulation engine.
- [x] Expose health, example, validation, simulation, and optimization endpoints.
- [x] Include responsive schedule, resource, order, and policy views.
- [x] Apply loopback-first binding, request limits, path constraints, and response security headers.
- [x] Package static assets and add HTTP-level regression coverage.
- [ ] Confirm hosted CI for the dashboard commit and perform a fresh clone verification.
