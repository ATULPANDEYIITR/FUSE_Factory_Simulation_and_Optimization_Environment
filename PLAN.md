# FUSE implementation plan

## Definition of done

- [x] Preserve the original repository state in the pushed `backup-before-agent` branch.
- [x] Implement validated factory, machine, job, and operation configuration models.
- [x] Implement deterministic, non-preemptive, event-driven multi-machine simulation.
- [x] Report flow, waiting, throughput, WIP, utilization, tardiness, setup, energy, and cost metrics.
- [x] Compare FIFO, SPT, EDD, and critical-ratio dispatch policies against selectable objectives.
- [x] Provide a documented Python CLI with safe JSON output handling.
- [x] Retain and build the existing C++17 target as a clearly scoped native SPT reference.
- [x] Add automated tests, examples, CI, and operational documentation.
- [x] Verify GitHub Actions across Python 3.11, 3.12, 3.13, and the C++17 native build (run #2, all jobs successful).
- [ ] Verify the committed state using a fresh network clone; the current execution environment cannot resolve github.com.
- [ ] Create the requested backup and release tags when tag-creation operations are available.

## Prioritized milestones

1. **P0 — Safety and baseline:** preserve the original commit, inspect files/history, and record baseline behavior.
2. **P0 — Simulation core:** configuration validation, event queue, routing, operation precedence, machine availability, and dispatch policies.
3. **P1 — Optimization and metrics:** deterministic policy search, production metrics, energy accounting, and structured JSON output.
4. **P1 — Quality controls:** unit/CLI tests, C++17 smoke target, CI workflow, and error handling.
5. **P1 — Documentation and release readiness:** setup, examples, architecture, configuration, limitations, troubleshooting, changelog, and progress.
6. **P2 — Final verification and release:** hosted CI passed on the implementation commit; fresh-clone verification and Git tag creation remain blocked by environment/tool limitations. No hosted deployment target exists for this local CLI.

## Decisions and scope

- The initial repository is a five-file scaffold with no dependencies or existing UI. The product is therefore delivered as a Python 3.11+ command-line/library application, not an unrelated web service.
- Scenario time is expressed in hours. Power in kW multiplied by simulated hours yields energy in kWh.
- Simulation is deterministic and non-preemptive. Jobs follow their declared operation sequence; each operation can run only on its explicitly eligible machines.
- Optimization evaluates supported dispatch rules. It is a transparent heuristic search, not a claim of global mathematical optimality.
- The C++17 target remains a small native single-machine SPT reference and smoke test. The full multi-machine engine is the Python implementation.
- No new external runtime dependency, cloud service, credential, license, repository visibility change, or production resource is introduced.
