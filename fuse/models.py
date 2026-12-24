"""Validated domain models and JSON configuration loading for FUSE."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping


class ConfigurationError(ValueError):
    """Raised when a factory configuration is invalid."""


def _object(value: Any, name: str) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise ConfigurationError(f"{name} must be a JSON object.")
    return value


def _only_keys(value: Mapping[str, Any], allowed: set[str], name: str) -> None:
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise ConfigurationError(f"{name} contains unsupported field(s): {', '.join(unknown)}.")


def _string(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(f"{name} must be a non-empty string.")
    return value.strip()


def _number(value: Any, name: str, *, minimum: float = 0.0, exclusive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigurationError(f"{name} must be a number.")
    result = float(value)
    if not math.isfinite(result):
        raise ConfigurationError(f"{name} must be finite.")
    invalid = result <= minimum if exclusive else result < minimum
    if invalid:
        operator = "greater than" if exclusive else "at least"
        raise ConfigurationError(f"{name} must be {operator} {minimum}.")
    return result


@dataclass(frozen=True, slots=True)
class Machine:
    id: str
    name: str
    power_kw: float = 0.0
    available_from: float = 0.0


@dataclass(frozen=True, slots=True)
class Operation:
    id: str
    processing_times: Mapping[str, float]
    family: str = "default"
    setup_time: float = 0.0


@dataclass(frozen=True, slots=True)
class Job:
    id: str
    release_time: float
    due_time: float | None
    weight: float
    operations: tuple[Operation, ...]


@dataclass(frozen=True, slots=True)
class FactoryConfig:
    machines: tuple[Machine, ...]
    jobs: tuple[Job, ...]
    energy_price_per_kwh: float = 0.15

    @classmethod
    def from_dict(cls, raw: Any) -> "FactoryConfig":
        data = _object(raw, "configuration")
        _only_keys(data, {"machines", "jobs", "energy_price_per_kwh"}, "configuration")

        raw_machines = data.get("machines")
        raw_jobs = data.get("jobs")
        if not isinstance(raw_machines, list) or not raw_machines:
            raise ConfigurationError("machines must be a non-empty array.")
        if not isinstance(raw_jobs, list) or not raw_jobs:
            raise ConfigurationError("jobs must be a non-empty array.")

        machines: list[Machine] = []
        machine_ids: set[str] = set()
        for index, item in enumerate(raw_machines):
            name = f"machines[{index}]"
            row = _object(item, name)
            _only_keys(row, {"id", "name", "power_kw", "available_from"}, name)
            machine_id = _string(row.get("id"), f"{name}.id")
            if machine_id in machine_ids:
                raise ConfigurationError(f"Duplicate machine id: {machine_id}.")
            machine_ids.add(machine_id)
            machines.append(
                Machine(
                    id=machine_id,
                    name=_string(row.get("name", machine_id), f"{name}.name"),
                    power_kw=_number(row.get("power_kw", 0), f"{name}.power_kw"),
                    available_from=_number(row.get("available_from", 0), f"{name}.available_from"),
                )
            )

        jobs: list[Job] = []
        job_ids: set[str] = set()
        for index, item in enumerate(raw_jobs):
            name = f"jobs[{index}]"
            row = _object(item, name)
            _only_keys(row, {"id", "release_time", "due_time", "weight", "operations"}, name)
            job_id = _string(row.get("id"), f"{name}.id")
            if job_id in job_ids:
                raise ConfigurationError(f"Duplicate job id: {job_id}.")
            job_ids.add(job_id)

            due_raw = row.get("due_time")
            due_time = None if due_raw is None else _number(due_raw, f"{name}.due_time")
            release_time = _number(row.get("release_time", 0), f"{name}.release_time")
            if due_time is not None and due_time < release_time:
                raise ConfigurationError(f"{name}.due_time cannot be earlier than release_time.")
            raw_operations = row.get("operations")
            if not isinstance(raw_operations, list) or not raw_operations:
                raise ConfigurationError(f"{name}.operations must be a non-empty array.")

            operations: list[Operation] = []
            operation_ids: set[str] = set()
            for op_index, raw_operation in enumerate(raw_operations):
                op_name = f"{name}.operations[{op_index}]"
                operation = _object(raw_operation, op_name)
                _only_keys(operation, {"id", "processing_times", "family", "setup_time"}, op_name)
                operation_id = _string(operation.get("id", f"OP{op_index + 1}"), f"{op_name}.id")
                if operation_id in operation_ids:
                    raise ConfigurationError(f"Duplicate operation id {operation_id} in job {job_id}.")
                operation_ids.add(operation_id)
                raw_times = _object(operation.get("processing_times"), f"{op_name}.processing_times")
                if not raw_times:
                    raise ConfigurationError(f"{op_name}.processing_times cannot be empty.")
                processing_times: dict[str, float] = {}
                for machine_id, duration in raw_times.items():
                    machine_key = _string(machine_id, f"{op_name}.processing_times key")
                    if machine_key not in machine_ids:
                        raise ConfigurationError(
                            f"{op_name} references unknown machine '{machine_key}'."
                        )
                    processing_times[machine_key] = _number(
                        duration, f"{op_name}.processing_times.{machine_key}", exclusive=True
                    )
                operations.append(
                    Operation(
                        id=operation_id,
                        processing_times=processing_times,
                        family=_string(operation.get("family", "default"), f"{op_name}.family"),
                        setup_time=_number(operation.get("setup_time", 0), f"{op_name}.setup_time"),
                    )
                )

            jobs.append(
                Job(
                    id=job_id,
                    release_time=release_time,
                    due_time=due_time,
                    weight=_number(row.get("weight", 1), f"{name}.weight", exclusive=True),
                    operations=tuple(operations),
                )
            )

        price = _number(data.get("energy_price_per_kwh", 0.15), "energy_price_per_kwh")
        return cls(machines=tuple(machines), jobs=tuple(jobs), energy_price_per_kwh=price)


def load_config(path: str | Path) -> FactoryConfig:
    """Load and validate a UTF-8 JSON factory scenario."""

    config_path = Path(path).expanduser()
    try:
        raw_text = config_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigurationError(f"Cannot read configuration '{config_path}': {exc}") from exc
    try:
        raw_data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ConfigurationError(
            f"Invalid JSON in '{config_path}' at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc
    return FactoryConfig.from_dict(raw_data)
