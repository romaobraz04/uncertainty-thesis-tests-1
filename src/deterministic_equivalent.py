"""Explicit-scenario MIP and its single-scenario nominal special case."""

from dataclasses import dataclass
from time import perf_counter

import numpy as np

from .instance import Instance, budget_scenarios
from .master import Master
from .solvers import TimeLimitReached, objective_bound, solve


@dataclass(frozen=True)
class Design:
    """Optimal cost and first-stage decisions for the specified scenarios."""

    value: float
    y: np.ndarray
    z: np.ndarray
    recourse_value: float
    lower_bound: float
    master_rows: int = 0
    master_cols: int = 0


def _solve_scenarios(instance: Instance, demands, *, time_limit: float | None = None) -> Design:
    """Build and solve one location MIP with the supplied demand vectors."""
    start = perf_counter()
    master = Master(instance, "location_transportation")
    for s, d in enumerate(demands):
        if time_limit is not None and perf_counter() - start >= time_limit:
            raise TimeLimitReached(master.problem.name)
        master.add_scenario(d, f"s{s}")
    remaining = None if time_limit is None else time_limit - (perf_counter() - start)
    value = solve(master.problem, time_limit=remaining)
    opened, capacity = master.decisions()
    return Design(
        value, opened, capacity, master.eta.value(), objective_bound(master.problem, value),
        master.problem.numConstraints(), len(master.problem.variables()),
    )


def solve_nominal(instance: Instance) -> Design:
    """Solve the first-stage and recourse problem at nominal demand."""
    return _solve_scenarios(instance, [instance.dbar])


def solve_deterministic_equivalent(
    instance: Instance, gamma: int, *, time_limit: float | None = None
) -> Design:
    """Minimize worst-case recourse for J <= 10, with an optional budget in seconds."""
    if instance.J > 10:
        raise ValueError("the deterministic equivalent supports at most 10 customers")
    demands = (instance.demand(g) for g in budget_scenarios(instance.J, gamma))
    return _solve_scenarios(instance, demands, time_limit=time_limit)
