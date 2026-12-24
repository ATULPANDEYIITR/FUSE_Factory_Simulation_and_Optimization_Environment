"""Dispatch-policy search for factory scenarios."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .models import FactoryConfig
from .simulator import POLICIES, simulate

OBJECTIVES = ("makespan", "total_tardiness", "weighted_tardiness", "energy_cost")


def optimize(
    config: FactoryConfig,
    objective: str = "makespan",
    policies: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Evaluate dispatch policies and return the best deterministic candidate."""

    if objective not in OBJECTIVES:
        raise ValueError(f"Unknown objective '{objective}'. Choose from: {', '.join(OBJECTIVES)}.")
    selected = tuple(dict.fromkeys(policies if policies is not None else POLICIES))
    if not selected:
        raise ValueError("At least one dispatch policy is required.")
    invalid = sorted(set(selected) - set(POLICIES))
    if invalid:
        raise ValueError(f"Unsupported dispatch policy(s): {', '.join(invalid)}.")

    results = [(policy, simulate(config, policy)) for policy in selected]
    results.sort(
        key=lambda item: (
            item[1]["summary"][objective],
            item[1]["summary"]["makespan"],
            item[0],
        )
    )
    best_policy, best_result = results[0]
    return {
        "objective": objective,
        "direction": "minimize",
        "best_policy": best_policy,
        "best_result": best_result,
        "candidates": [
            {
                "policy": policy,
                "objective_value": result["summary"][objective],
                "makespan": result["summary"]["makespan"],
                "total_tardiness": result["summary"]["total_tardiness"],
                "weighted_tardiness": result["summary"]["weighted_tardiness"],
                "energy_cost": result["summary"]["energy_cost"],
            }
            for policy, result in results
        ],
    }
