"""Primal and dual transportation recourse for fixed capacity and demand."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pulp
from numpy.typing import ArrayLike, NDArray

from .instance import Instance
from .solvers import solve


@dataclass(frozen=True)
class PrimalResult:
    """Optimal recourse value, shipments, and unmet demand."""

    value: float
    x: NDArray[np.float64]
    u: NDArray[np.float64]


@dataclass(frozen=True)
class DualResult:
    """Optimal recourse value and demand and capacity multipliers."""

    value: float
    pi: NDArray[np.float64]
    mu: NDArray[np.float64]


def nonnegative_vector(values: ArrayLike, size: int, name: str) -> NDArray[np.float64]:
    """Convert a finite nonnegative model input to a vector of the required size."""
    vector = np.asarray(values, dtype=float)
    if vector.shape != (size,) or not np.isfinite(vector).all() or (vector < 0).any():
        raise ValueError(f"{name} must be a finite nonnegative vector of length {size}")
    return vector


def add_recourse(
    problem: pulp.LpProblem,
    instance: Instance,
    z: Sequence[float | pulp.LpVariable] | NDArray,
    d: ArrayLike,
    name: str,
) -> tuple[NDArray[np.object_], NDArray[np.object_], pulp.LpAffineExpression]:
    """Add a named recourse block using numeric or shared first-stage capacities."""
    demand = nonnegative_vector(d, instance.J, "d")
    x = np.array(
        [
            [pulp.LpVariable(f"x_{name}_{i}_{j}", lowBound=0) for j in range(instance.J)]
            for i in range(instance.I)
        ],
        dtype=object,
    )
    u = np.array(
        [pulp.LpVariable(f"u_{name}_{j}", lowBound=0) for j in range(instance.J)],
        dtype=object,
    )

    for i in range(instance.I):
        problem += pulp.lpSum(x[i, :]) <= z[i], f"capacity_{name}_{i}"
    for j in range(instance.J):
        problem += pulp.lpSum(x[:, j]) + u[j] >= float(demand[j]), f"demand_{name}_{j}"

    cost = pulp.lpSum(
        float(instance.c[i, j]) * x[i, j]
        for i in range(instance.I)
        for j in range(instance.J)
    ) + pulp.lpSum(float(instance.p[j]) * u[j] for j in range(instance.J))
    return x, u, cost


def solve_primal(instance: Instance, z: ArrayLike, d: ArrayLike) -> PrimalResult:
    """Solve the primal transportation LP for fixed capacity and demand."""
    capacity = nonnegative_vector(z, instance.I, "z")
    problem = pulp.LpProblem("recourse_primal", pulp.LpMinimize)
    x, u, cost = add_recourse(problem, instance, capacity, d, "fixed")
    problem += cost
    value = solve(problem)
    return PrimalResult(
        value,
        np.array([[variable.varValue for variable in row] for row in x], dtype=float),
        np.array([variable.varValue for variable in u], dtype=float),
    )


def add_dual(
    problem: pulp.LpProblem, instance: Instance
) -> tuple[list[pulp.LpVariable], list[pulp.LpVariable]]:
    """Add dual feasible-region variables and constraints shared with separation."""
    pi = [
        pulp.LpVariable(f"pi_{j}", lowBound=0, upBound=float(instance.p[j]))
        for j in range(instance.J)
    ]
    mu = [pulp.LpVariable(f"mu_{i}", lowBound=0) for i in range(instance.I)]
    for i in range(instance.I):
        for j in range(instance.J):
            problem += pi[j] - mu[i] <= float(instance.c[i, j]), f"route_{i}_{j}"
    return pi, mu


def solve_dual(instance: Instance, z: ArrayLike, d: ArrayLike) -> DualResult:
    """Solve the explicit dual transportation LP for fixed capacity and demand."""
    capacity = nonnegative_vector(z, instance.I, "z")
    demand = nonnegative_vector(d, instance.J, "d")
    problem = pulp.LpProblem("recourse_dual", pulp.LpMaximize)
    pi, mu = add_dual(problem, instance)
    problem += pulp.lpDot(demand, pi) - pulp.lpDot(capacity, mu)
    value = solve(problem)
    return DualResult(
        value,
        np.array([variable.varValue for variable in pi], dtype=float),
        np.array([variable.varValue for variable in mu], dtype=float),
    )
