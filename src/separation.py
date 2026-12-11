"""Exact worst-case recourse for fixed first-stage capacities."""

from dataclasses import dataclass
from time import perf_counter

import numpy as np
import pulp
from numpy.typing import ArrayLike, NDArray

from .instance import Instance, validate_gamma
from .recourse import add_dual, nonnegative_vector
from .solvers import TimeLimitReached, objective_bound, solve


@dataclass(frozen=True)
class SeparationResult:
    """Worst-case recourse value, binary deviations, and optimal multipliers."""

    value: float
    g: NDArray[np.int_]
    pi: NDArray[np.float64]
    mu: NDArray[np.float64]
    upper_bound: float


def separate(
    instance: Instance, z: ArrayLike, gamma: int, *, time_limit: float | None = None
) -> SeparationResult:
    """Maximize dual recourse over the binary vertices of the demand budget."""
    started = perf_counter()
    capacity = nonnegative_vector(z, instance.I, "z")
    budget = min(validate_gamma(gamma), instance.J)
    if time_limit is not None and perf_counter() - started >= time_limit:
        raise TimeLimitReached("separation")
    problem = pulp.LpProblem("separation", pulp.LpMaximize)
    pi, mu = add_dual(problem, instance)
    g = [pulp.LpVariable(f"g_{j}", cat=pulp.LpBinary) for j in range(instance.J)]
    w = [pulp.LpVariable(f"w_{j}", lowBound=0) for j in range(instance.J)]

    problem += pulp.lpSum(g) <= budget, "budget"
    for j in range(instance.J):
        penalty = float(instance.p[j])
        problem += w[j] <= pi[j], f"product_pi_{j}"
        problem += w[j] <= penalty * g[j], f"product_g_{j}"
        problem += w[j] >= pi[j] - penalty * (1 - g[j]), f"product_lower_{j}"

    problem += (
        pulp.lpDot(instance.dbar, pi)
        + pulp.lpDot(instance.dhat, w)
        - pulp.lpDot(capacity, mu)
    )
    remaining = None if time_limit is None else time_limit - (perf_counter() - started)
    value = solve(problem, time_limit=remaining)
    return SeparationResult(
        value,
        np.array([round(variable.varValue) for variable in g], dtype=int),
        np.array([variable.varValue for variable in pi], dtype=float),
        np.array([variable.varValue for variable in mu], dtype=float),
        objective_bound(problem, value),
    )
