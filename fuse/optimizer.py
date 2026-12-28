"""Dispatch-policy search for factory scenarios."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .models import FactoryConfig
from .simulator import POLICIES, simulate

OBJECTIVES = ("makespan", "total_tardiness", "weighted_tardiness", "energy_cost")
PARETO_OBJECTIVES = ("makespan", "weighted_tardiness", "energy_cost", "total_setup_time")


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


def pareto_frontier(
    config: FactoryConfig,
    objectives: Iterable[str] | None = None,
    policies: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Return non-dominated built-in dispatch policies for minimized metrics.

    This is a trade-off analysis of the supported heuristics, not a global
    search over all possible schedules or a proof of global optimality.
    """
    selected_objectives = tuple(
        dict.fromkeys(objectives if objectives is not None else PARETO_OBJECTIVES[:3])
    )
    if not selected_objectives:
        raise ValueError("At least one Pareto objective is required.")
    invalid_objectives = sorted(set(selected_objectives) - set(PARETO_OBJECTIVES))
    if invalid_objectives:
        raise ValueError(
            f"Unknown Pareto objective(s): {', '.join(invalid_objectives)}. "
            f"Choose from: {', '.join(PARETO_OBJECTIVES)}."
        )

    selected_policies = tuple(dict.fromkeys(policies if policies is not None else POLICIES))
    if not selected_policies:
        raise ValueError("At least one dispatch policy is required.")
    invalid_policies = sorted(set(selected_policies) - set(POLICIES))
    if invalid_policies:
        raise ValueError(f"Unsupported dispatch policy(s): {', '.join(invalid_policies)}.")

    candidates = []
    for policy in selected_policies:
        result = simulate(config, policy)
        metrics = {
            objective: float(result["summary"][objective])
            for objective in selected_objectives
        }
        candidates.append({"policy": policy, "metrics": metrics})

    def dominates(left: dict[str, Any], right: dict[str, Any]) -> bool:
        no_worse = all(
            left["metrics"][name] <= right["metrics"][name]
            for name in selected_objectives
        )
        strictly_better = any(
            left["metrics"][name] < right["metrics"][name]
            for name in selected_objectives
        )
        return no_worse and strictly_better

    frontier, dominated = [], []
    for candidate in candidates:
        dominators = [
            other["policy"] for other in candidates
            if other["policy"] != candidate["policy"] and dominates(other, candidate)
        ]
        row = {"policy": candidate["policy"], "metrics": candidate["metrics"]}
        if dominators:
            row["dominated_by"] = sorted(dominators)
            dominated.append(row)
        else:
            frontier.append(row)

    sort_key = lambda row: (
        tuple(row["metrics"][name] for name in selected_objectives),
        row["policy"],
    )
    frontier.sort(key=sort_key)
    dominated.sort(key=sort_key)
    return {
        "direction": "minimize",
        "objectives": list(selected_objectives),
        "candidate_count": len(candidates),
        "frontier_count": len(frontier),
        "frontier": frontier,
        "dominated": dominated,
    }
