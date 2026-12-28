"""Independent validation of FUSE simulation schedules."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from .models import FactoryConfig

_TOLERANCE = 1e-6


def verify_schedule(
    config: FactoryConfig,
    result: Any,
    *,
    tolerance: float = _TOLERANCE,
) -> dict[str, Any]:
    """Check schedule integrity without changing or re-running the schedule.

    The verifier validates the result against the source scenario. It is
    intentionally independent from the simulator's event loop so exported
    results can be checked before downstream use.
    """
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)):
        raise ValueError("tolerance must be a finite non-negative number.")
    tolerance = float(tolerance)
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("tolerance must be a finite non-negative number.")

    violations: list[dict[str, str]] = []

    def issue(code: str, message: str) -> None:
        violations.append({"code": code, "message": message})

    if not isinstance(result, dict):
        return {
            "valid": False,
            "checks": {"expected_operations": sum(len(job.operations) for job in config.jobs)},
            "violations": [{"code": "invalid_result", "message": "Result must be a JSON object."}],
        }

    raw_operations = result.get("operations")
    if not isinstance(raw_operations, list):
        issue("missing_operations", "Result must contain an operations array.")
        raw_operations = []

    machine_by_id = {machine.id: machine for machine in config.machines}
    job_by_id = {job.id: job for job in config.jobs}
    expected: dict[tuple[str, str], tuple[int, Any]] = {}
    for job in config.jobs:
        for index, operation in enumerate(job.operations):
            expected[(job.id, operation.id)] = (index, operation)

    seen: set[tuple[str, str]] = set()
    accepted_rows: list[dict[str, Any]] = []
    rows_by_machine: dict[str, list[dict[str, Any]]] = defaultdict(list)
    rows_by_job: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def number(row: dict[str, Any], field: str, key: tuple[str, str]) -> float | None:
        value = row.get(field)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            issue("invalid_time", f"Operation {key[0]}/{key[1]} has an invalid {field}.")
            return None
        return float(value)

    for position, row in enumerate(raw_operations):
        if not isinstance(row, dict):
            issue("invalid_operation_row", f"Operation row {position} must be an object.")
            continue

        job_id = row.get("job_id")
        operation_id = row.get("operation_id")
        key = (job_id, operation_id) if isinstance(job_id, str) and isinstance(operation_id, str) else None
        if key is None or key not in expected:
            issue("unknown_operation", f"Operation row {position} does not reference a known job operation.")
            continue
        if key in seen:
            issue("duplicate_operation", f"Operation {job_id}/{operation_id} appears more than once.")
            continue
        seen.add(key)

        machine_id = row.get("machine_id")
        if not isinstance(machine_id, str) or machine_id not in machine_by_id:
            issue("unknown_machine", f"Operation {job_id}/{operation_id} references an unknown machine.")
            continue

        index, operation = expected[key]
        machine = machine_by_id[machine_id]
        job = job_by_id[job_id]
        if machine_id not in operation.processing_times:
            issue("ineligible_machine", f"Machine {machine_id} cannot process {job_id}/{operation_id}.")

        start = number(row, "start_time", key)
        setup = number(row, "setup_time", key)
        processing = number(row, "processing_time", key)
        end = number(row, "end_time", key)
        if None in (start, setup, processing, end):
            continue

        accepted = {
            "job_id": job_id,
            "operation_id": operation_id,
            "machine_id": machine_id,
            "start_time": start,
            "setup_time": setup,
            "processing_time": processing,
            "end_time": end,
            "family": operation.family,
            "operation_index": index,
        }
        accepted_rows.append(accepted)
        rows_by_machine[machine_id].append(accepted)
        rows_by_job[job_id].append(accepted)

        if start < -tolerance:
            issue("negative_start", f"Operation {job_id}/{operation_id} starts before time zero.")
        if start + tolerance < max(job.release_time, machine.available_from):
            issue("availability_violation", f"Operation {job_id}/{operation_id} starts before job or machine availability.")
        if setup < -tolerance:
            issue("negative_setup", f"Operation {job_id}/{operation_id} has negative setup time.")
        if processing <= 0:
            issue("invalid_processing_time", f"Operation {job_id}/{operation_id} must have positive processing time.")
        expected_processing = operation.processing_times.get(machine_id)
        if expected_processing is not None and not math.isclose(
            processing, expected_processing, rel_tol=0.0, abs_tol=tolerance
        ):
            issue("processing_time_mismatch", f"Operation {job_id}/{operation_id} does not match its configured processing time.")
        if not math.isclose(end, start + setup + processing, rel_tol=0.0, abs_tol=tolerance):
            issue("duration_mismatch", f"Operation {job_id}/{operation_id} end time does not equal start + setup + processing.")
        if row.get("family") != operation.family:
            issue("family_mismatch", f"Operation {job_id}/{operation_id} has a family different from its scenario definition.")

    for key in sorted(set(expected) - seen):
        issue("missing_operation", f"Operation {key[0]}/{key[1]} is missing from the schedule.")

    for machine_id, rows in rows_by_machine.items():
        ordered = sorted(rows, key=lambda item: (item["start_time"], item["end_time"], item["job_id"]))
        previous_end: float | None = None
        previous_family: str | None = None
        for row in ordered:
            if previous_end is not None and row["start_time"] + tolerance < previous_end:
                issue("machine_overlap", f"Machine {machine_id} has overlapping operations.")
            _, operation = expected[(row["job_id"], row["operation_id"])]
            expected_setup = (
                operation.setup_time
                if previous_family is not None and previous_family != operation.family
                else 0.0
            )
            if not math.isclose(row["setup_time"], expected_setup, rel_tol=0.0, abs_tol=tolerance):
                issue("setup_transition_mismatch", f"Operation {row['job_id']}/{row['operation_id']} has an incorrect family-change setup.")
            previous_end = max(previous_end if previous_end is not None else row["end_time"], row["end_time"])
            previous_family = operation.family

    for job_id, rows in rows_by_job.items():
        ordered = sorted(rows, key=lambda item: item["operation_index"])
        for previous, current in zip(ordered, ordered[1:]):
            if current["start_time"] + tolerance < previous["end_time"]:
                issue("precedence_violation", f"Job {job_id} starts an operation before its predecessor completes.")

    expected_job_ids = set(job_by_id)
    raw_jobs = result.get("jobs")
    if not isinstance(raw_jobs, list):
        issue("missing_job_metrics", "Result must contain a jobs array.")
        raw_jobs = []
    job_metrics = {
        row.get("job_id"): row
        for row in raw_jobs
        if isinstance(row, dict) and isinstance(row.get("job_id"), str)
    }
    for job_id in sorted(expected_job_ids):
        rows = rows_by_job.get(job_id, [])
        if len(rows) != len(job_by_id[job_id].operations):
            continue
        final_row = max(rows, key=lambda item: item["operation_index"])
        metric = job_metrics.get(job_id)
        if metric is None:
            issue("missing_job_metric", f"Result has no completion metrics for job {job_id}.")
            continue
        completion = metric.get("completion_time")
        if (
            isinstance(completion, bool)
            or not isinstance(completion, (int, float))
            or not math.isfinite(float(completion))
            or not math.isclose(float(completion), final_row["end_time"], rel_tol=0.0, abs_tol=tolerance)
        ):
            issue("completion_mismatch", f"Job {job_id} completion metric does not match its final operation.")

    summary = result.get("summary")
    if not isinstance(summary, dict):
        issue("missing_summary", "Result must contain a summary object.")
    else:
        operations_completed = summary.get("operations_completed")
        if operations_completed != len(seen):
            issue("operation_count_mismatch", "Summary operation count does not match the schedule rows.")
        if accepted_rows:
            actual_makespan = max(row["end_time"] for row in accepted_rows)
            reported_makespan = summary.get("makespan")
            if (
                isinstance(reported_makespan, bool)
                or not isinstance(reported_makespan, (int, float))
                or not math.isfinite(float(reported_makespan))
                or not math.isclose(float(reported_makespan), actual_makespan, rel_tol=0.0, abs_tol=tolerance)
            ):
                issue("makespan_mismatch", "Summary makespan does not match the latest scheduled completion.")

    return {
        "valid": not violations,
        "checks": {
            "expected_operations": len(expected),
            "scheduled_operations": len(seen),
            "accepted_timing_rows": len(accepted_rows),
            "machines_checked": len(rows_by_machine),
            "jobs_checked": len(rows_by_job),
        },
        "violations": violations,
    }
