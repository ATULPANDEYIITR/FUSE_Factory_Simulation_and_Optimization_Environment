"""Deterministic event-driven discrete manufacturing simulation."""

from __future__ import annotations

import heapq
import math
from typing import Any

from .models import FactoryConfig, Job, Operation

POLICIES = ("fifo", "spt", "edd", "critical_ratio")
_EPSILON = 1e-9


def _remaining_work(job: Job, operation_index: int) -> float:
    return sum(min(operation.processing_times.values()) for operation in job.operations[operation_index:])


def _priority_key(
    policy: str,
    job: Job,
    operation: Operation,
    machine_id: str,
    now: float,
    ready_time: float,
    operation_index: int,
) -> tuple[Any, ...]:
    duration = operation.processing_times[machine_id]
    if policy == "fifo":
        return (ready_time, job.release_time, job.id, duration, machine_id)
    if policy == "spt":
        return (duration, ready_time, job.id, machine_id)
    if policy == "edd":
        due = math.inf if job.due_time is None else job.due_time
        return (due, ready_time, job.id, duration, machine_id)
    remaining = max(_remaining_work(job, operation_index), _EPSILON)
    ratio = math.inf if job.due_time is None else (job.due_time - now) / remaining
    return (ratio, job.due_time if job.due_time is not None else math.inf, ready_time, job.id, machine_id)


def simulate(config: FactoryConfig, policy: str = "spt") -> dict[str, Any]:
    """Run a deterministic non-preemptive job-shop simulation.

    Time values are expressed in hours. An operation may run on any machine
    listed in its processing_times map. Operations within each job execute
    sequentially; machines execute at most one operation at a time.
    """

    if policy not in POLICIES:
        raise ValueError(f"Unknown dispatch policy '{policy}'. Choose from: {', '.join(POLICIES)}.")

    jobs_by_id = {job.id: job for job in config.jobs}
    machine_by_id = {machine.id: machine for machine in config.machines}
    next_operation = {job.id: 0 for job in config.jobs}
    job_ready_at = {job.id: job.release_time for job in config.jobs}
    job_running = {job.id: False for job in config.jobs}
    job_wait = {job.id: 0.0 for job in config.jobs}
    job_completion: dict[str, float] = {}

    machine_busy = {machine.id: False for machine in config.machines}
    machine_last_family: dict[str, str | None] = {machine.id: None for machine in config.machines}
    machine_busy_time = {machine.id: 0.0 for machine in config.machines}
    machine_processing_time = {machine.id: 0.0 for machine in config.machines}
    machine_setup_time = {machine.id: 0.0 for machine in config.machines}

    # Event tuple: end, machine, job, operation index, start, setup, process, family, ready.
    events: list[tuple[float, str, str, int, float, float, float, str, float]] = []
    timeline: list[dict[str, Any]] = []
    now = 0.0
    completed_jobs = 0

    while completed_jobs < len(config.jobs):
        # Greedily match the highest-priority ready job/machine pair.
        while True:
            candidates: list[tuple[tuple[Any, ...], str, str, Operation, float]] = []
            for machine_id, machine in machine_by_id.items():
                if machine_busy[machine_id] or machine.available_from > now + _EPSILON:
                    continue
                for job in config.jobs:
                    index = next_operation[job.id]
                    if job_running[job.id] or index >= len(job.operations):
                        continue
                    if job_ready_at[job.id] > now + _EPSILON:
                        continue
                    operation = job.operations[index]
                    if machine_id not in operation.processing_times:
                        continue
                    key = _priority_key(policy, job, operation, machine_id, now, job_ready_at[job.id], index)
                    candidates.append((key, machine_id, job.id, operation, operation.processing_times[machine_id]))
            if not candidates:
                break
            _, machine_id, job_id, operation, process_duration = min(candidates, key=lambda row: row[0])
            machine = machine_by_id[machine_id]
            previous_family = machine_last_family[machine_id]
            setup_duration = operation.setup_time if previous_family is not None and previous_family != operation.family else 0.0
            start_time = now
            end_time = start_time + setup_duration + process_duration
            ready_time = job_ready_at[job_id]

            machine_busy[machine_id] = True
            job_running[job_id] = True
            job_wait[job_id] += max(0.0, start_time - ready_time)
            machine_busy_time[machine_id] += setup_duration + process_duration
            machine_processing_time[machine_id] += process_duration
            machine_setup_time[machine_id] += setup_duration
            heapq.heappush(
                events,
                (
                    end_time,
                    machine_id,
                    job_id,
                    next_operation[job_id],
                    start_time,
                    setup_duration,
                    process_duration,
                    operation.family,
                    ready_time,
                ),
            )

        if completed_jobs >= len(config.jobs):
            break

        future_times = [event[0] for event in events]
        future_times.extend(
            ready_time
            for job_id, ready_time in job_ready_at.items()
            if not job_running[job_id] and next_operation[job_id] < len(jobs_by_id[job_id].operations)
            and ready_time > now + _EPSILON
        )
        future_times.extend(
            machine.available_from
            for machine in config.machines
            if not machine_busy[machine.id] and machine.available_from > now + _EPSILON
        )
        if not future_times:
            raise RuntimeError("Simulation reached a deadlock: no operation can start and no event remains.")
        now = min(future_times)

        while events and events[0][0] <= now + _EPSILON:
            (
                end_time,
                machine_id,
                job_id,
                operation_index,
                start_time,
                setup_duration,
                process_duration,
                family,
                ready_time,
            ) = heapq.heappop(events)
            operation = jobs_by_id[job_id].operations[operation_index]
            timeline.append(
                {
                    "job_id": job_id,
                    "operation_id": operation.id,
                    "machine_id": machine_id,
                    "family": family,
                    "ready_time": round(ready_time, 6),
                    "start_time": round(start_time, 6),
                    "setup_time": round(setup_duration, 6),
                    "processing_time": round(process_duration, 6),
                    "end_time": round(end_time, 6),
                }
            )
            machine_busy[machine_id] = False
            machine_last_family[machine_id] = family
            job_running[job_id] = False
            next_operation[job_id] = operation_index + 1
            job_ready_at[job_id] = end_time
            if next_operation[job_id] >= len(jobs_by_id[job_id].operations):
                job_completion[job_id] = end_time
                completed_jobs += 1

    makespan = max(job_completion.values(), default=0.0)
    job_rows: list[dict[str, Any]] = []
    total_flow_time = 0.0
    total_tardiness = 0.0
    weighted_tardiness = 0.0
    late_jobs = 0
    due_jobs = 0

    for job in config.jobs:
        completion = job_completion[job.id]
        flow_time = completion - job.release_time
        tardiness = 0.0 if job.due_time is None else max(0.0, completion - job.due_time)
        if job.due_time is not None:
            due_jobs += 1
            total_tardiness += tardiness
            weighted_tardiness += tardiness * job.weight
            late_jobs += tardiness > _EPSILON
        total_flow_time += flow_time
        job_rows.append(
            {
                "job_id": job.id,
                "release_time": round(job.release_time, 6),
                "due_time": None if job.due_time is None else round(job.due_time, 6),
                "completion_time": round(completion, 6),
                "flow_time": round(flow_time, 6),
                "waiting_time": round(job_wait[job.id], 6),
                "tardiness": round(tardiness, 6),
                "weighted_tardiness": round(tardiness * job.weight, 6),
            }
        )

    machine_rows: list[dict[str, Any]] = []
    total_available_time = 0.0
    total_busy_time = sum(machine_busy_time.values())
    total_energy_kwh = 0.0
    for machine in config.machines:
        available_time = max(0.0, makespan - machine.available_from)
        total_available_time += available_time
        busy_time = machine_busy_time[machine.id]
        utilization = 0.0 if available_time <= _EPSILON else busy_time / available_time
        energy = busy_time * machine.power_kw
        total_energy_kwh += energy
        machine_rows.append(
            {
                "machine_id": machine.id,
                "machine_name": machine.name,
                "available_time": round(available_time, 6),
                "busy_time": round(busy_time, 6),
                "processing_time": round(machine_processing_time[machine.id], 6),
                "setup_time": round(machine_setup_time[machine.id], 6),
                "utilization": round(utilization, 6),
                "energy_kwh": round(energy, 6),
            }
        )

    operations = sorted(timeline, key=lambda row: (row["start_time"], row["machine_id"], row["job_id"]))
    return {
        "policy": policy,
        "time_unit": "hours",
        "summary": {
            "jobs_completed": len(config.jobs),
            "operations_completed": len(operations),
            "makespan": round(makespan, 6),
            "throughput_per_hour": round(len(config.jobs) / makespan, 6) if makespan > _EPSILON else 0.0,
            "average_flow_time": round(total_flow_time / len(config.jobs), 6),
            "average_waiting_time": round(sum(job_wait.values()) / len(config.jobs), 6),
            "average_wip": round(total_flow_time / makespan, 6) if makespan > _EPSILON else 0.0,
            "total_processing_time": round(sum(machine_processing_time.values()), 6),
            "total_setup_time": round(sum(machine_setup_time.values()), 6),
            "total_busy_time": round(total_busy_time, 6),
            "system_utilization": round(total_busy_time / total_available_time, 6)
            if total_available_time > _EPSILON else 0.0,
            "total_tardiness": round(total_tardiness, 6),
            "weighted_tardiness": round(weighted_tardiness, 6),
            "late_jobs": int(late_jobs),
            "due_jobs": due_jobs,
            "on_time_rate": round((due_jobs - late_jobs) / due_jobs, 6) if due_jobs else None,
            "energy_kwh": round(total_energy_kwh, 6),
            "energy_cost": round(total_energy_kwh * config.energy_price_per_kwh, 6),
        },
        "machines": machine_rows,
        "jobs": job_rows,
        "operations": operations,
    }
