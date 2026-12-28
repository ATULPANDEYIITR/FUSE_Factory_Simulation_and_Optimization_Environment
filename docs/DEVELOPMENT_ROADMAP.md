# FUSE development roadmap

This roadmap is based on inspection of the existing Python discrete-event engine, browser dashboard, standard-library HTTP API, C++17 reference target, packaging metadata, tests, and GitHub Actions workflow.

## Current architectural baseline

FUSE is a local-first Python package with zero third-party runtime dependencies. It provides validated JSON scenarios, deterministic multi-machine scheduling, four dispatch heuristics, policy scoring, a browser operations dashboard, and a native C++17 single-machine reference. The initial implementation intentionally has no database, account system, cloud dependency, or hosted deployment.

## Prioritized development opportunities

| Priority | Area | Opportunity | Rationale / acceptance direction | Status |
|---|---|---|---|---|
| P0 | QA / CI | Repair dashboard HTTP regression tests | Align the test with the shared response helper and verify early rejection without sending an oversized body | Completed |
| P0 | DevOps | Run CI on feature branch pushes | Detect regressions before opening or merging a pull request | Completed |
| P1 | Optimization | Multi-objective Pareto frontier | Expose non-dominated policies across makespan, tardiness, energy and setup time | Completed |
| P1 | API | Pareto analysis endpoint | Make trade-off reports available to automation clients | Completed |
| P1 | Frontend | Pareto policy comparison view | Surface non-dominated scheduling choices in the local dashboard | Completed |
| P1 | Verification | Independent schedule integrity checker | Check operation completeness, precedence, machine exclusivity, eligibility and timing arithmetic | Planned |
| P1 | CLI | Result verification command | Verify a produced schedule against its source scenario before operational use | Planned |
| P1 | Data export | CSV exports for operations, jobs and machines | Support spreadsheet and downstream BI workflows without runtime dependencies | Planned |
| P1 | Analytics | Workload and capacity diagnostics | Identify concentrated machine load and routing flexibility from scenario data | Planned |
| P1 | Reproducibility | Run manifest and scenario fingerprint | Tie outputs to an exact scenario hash, engine version, policy and configuration | Planned |
| P1 | Testing | Property-style scheduling invariants | Exercise many deterministic scenarios and assert no overlap or precedence violations | Planned |
| P1 | Security | Negative HTTP and path-boundary test suite | Cover malformed lengths, encodings, path traversal and unsupported methods | Planned |
| P1 | DevOps | Static analysis and dependency posture reporting | Add Python/C++ quality checks without making runtime dependencies mandatory | Planned |
| P2 | Simulation | Machine shift calendars | Model recurring availability windows and off-shift waiting explicitly | Planned |
| P2 | Simulation | Planned maintenance and downtime windows | Model blocked periods and quantify schedule resilience | Planned |
| P2 | Simulation | Buffers and inter-machine transfer times | Extend the flow model beyond independent machine queues | Planned |
| P2 | Simulation | Labor and operator constraints | Represent shared labor resources and skill eligibility | Planned |
| P2 | Reliability | Stochastic failure and repair replications | Add seeded Monte Carlo experiments and confidence intervals | Planned |
| P2 | Optimization | Sequence-dependent setup matrices | Replace scalar setup assumptions with transition-specific costs | Planned |
| P2 | Optimization | Larger neighborhood/metaheuristic search | Explore schedules beyond built-in dispatch rules with explicit limits | Planned |
| P2 | Frontend | Accessible schedule filters and drill-down | Improve keyboard use, table semantics and large-scenario navigation | Planned |
| P2 | Observability | Structured run logs and local audit history | Provide reproducible local run records without a server database | Planned |
| P2 | Performance | Synthetic benchmark suite | Track runtime and memory as job, operation and machine counts grow | Planned |
| P3 | Deployment | Optional container profile | Package for controlled internal deployment only after an authentication/network boundary is defined | Planned |
| P3 | Integration | Import/export contracts | Support downstream MES/ERP adapters without hard-coding a vendor integration | Planned |

## Guardrails

- Preserve deterministic behavior for the same scenario and dispatch policy.
- Keep the standard-library runtime baseline unless an optional dependency has a measured benefit.
- Do not represent policy enumeration as an exact or globally optimal scheduler.
- Keep the browser server loopback-first; do not expose an unauthenticated production network service.
- Introduce calendars, downtime, buffers, labor, or stochastic behavior only with explicit, documented metric semantics and regression tests.
- Keep operational scenario data local unless an integration is deliberately designed and reviewed.
