"""Evaluate fixed facility designs on paired demand samples and worst cases."""

from collections.abc import Iterable, Iterator
from itertools import combinations
from math import isfinite
from time import perf_counter

import numpy as np
import pulp
from numpy.typing import ArrayLike

from .instance import Instance, validate_gamma
from .recourse import add_recourse, nonnegative_vector
from .separation import separate
from .solvers import ReusableRhsLP, TimeLimitReached


SAMPLE_COUNT = 2000
SHORTAGE_TOL = 1e-7
SAMPLING_STREAMS = {"uniform": 1, "stress": 2}
EVALUATION_FIELDS = (
    "I", "J", "gamma_design", "seed", "evaluation", "gamma_eval", "status",
    "sample_count", "mean_total_cost", "std_total_cost", "p95_total_cost",
    "shortage_frequency", "evaluation_time",
)


def evaluation_cells(customers: int) -> tuple[tuple[str, int | None], ...]:
    """List the nominal, budgeted, and sampled evaluation cells for one design."""
    budgets = dict.fromkeys((1, (customers + 3) // 4, (customers + 1) // 2))
    return (
        ("nominal", None), *(("worst_case", budget) for budget in budgets),
        ("uniform", None), ("stress", None),
    )


def sampled_demands(
    instance: Instance, seed: int, evaluation: str, *, sample_count: int = SAMPLE_COUNT
) -> np.ndarray:
    """Draw independent streams shared by every design of the same instance."""
    if evaluation not in SAMPLING_STREAMS:
        raise ValueError(f"Unknown sampling method {evaluation!r}")
    entropy = [instance.I, instance.J, seed, SAMPLING_STREAMS[evaluation]]
    rng = np.random.default_rng(np.random.SeedSequence(entropy))
    if evaluation == "uniform":
        g = rng.random((sample_count, instance.J))
    else:
        stressed = (instance.J + 3) // 4
        g = np.zeros((sample_count, instance.J))
        for row in g:
            row[rng.choice(instance.J, stressed, replace=False)] = 1
    return instance.dbar + instance.dhat * g


def _fixed_recourse(instance: Instance, y: ArrayLike, z: ArrayLike):
    """Validate the design and build its reusable transportation LP."""
    y = np.asarray(y)
    z = nonnegative_vector(z, instance.I, "z")
    if y.shape != (instance.I,) or not np.isin(y, [0, 1]).all():
        raise ValueError("y must contain one binary opening indicator per facility")
    if np.any(z > instance.K * y + SHORTAGE_TOL):
        raise ValueError("capacity exceeds the open facilities' upper bounds")
    first_stage = float(instance.f @ y + instance.a @ z)
    problem = pulp.LpProblem("evaluation_recourse", pulp.LpMinimize)
    _, u, cost = add_recourse(problem, instance, z, instance.dbar, "fixed")
    problem += cost
    lp = ReusableRhsLP(problem, [f"demand_fixed_{j}" for j in range(instance.J)])
    return z, first_stage, lp, tuple(u)


def _evaluation_row(instance, gamma_design, seed, evaluation, gamma_eval):
    """Initialize an evaluation row with no solved observations."""
    return dict(
        I=instance.I, J=instance.J, gamma_design=gamma_design, seed=seed,
        evaluation=evaluation, gamma_eval="" if gamma_eval is None else gamma_eval,
        status="optimal", sample_count=0, mean_total_cost="", std_total_cost="",
        p95_total_cost="", shortage_frequency="", evaluation_time=0.0,
    )


def evaluate_design(
    instance: Instance, gamma_design: int, seed: int, y: ArrayLike, z: ArrayLike, *,
    time_limit: float = 600.0, cells: Iterable[tuple[str, int | None]] | None = None,
) -> Iterator[dict]:
    """Yield each completed cell, reusing one recourse LP for the fixed design.

    Costs include the first stage. Standard deviations use the population
    convention, so a single nominal or worst-case observation has zero spread.
    An unfinished worst-case search has no valid point statistic.
    """
    z, first_stage, lp, shortage_variables = _fixed_recourse(instance, y, z)

    for evaluation, gamma_eval in evaluation_cells(instance.J) if cells is None else cells:
        started = perf_counter()
        row = _evaluation_row(instance, gamma_design, seed, evaluation, gamma_eval)
        worst = None
        if evaluation == "worst_case":
            if gamma_eval is None:
                raise ValueError("gamma_eval is required for worst-case evaluation")
            try:
                worst = separate(instance, z, gamma_eval, time_limit=time_limit)
            except TimeLimitReached:
                row.update(status="time_limit", evaluation_time=perf_counter() - started)
                yield row
                continue
            demands = (instance.demand(worst.g),)
        elif evaluation == "nominal":
            demands = (instance.dbar,)
        else:
            demands = sampled_demands(instance, seed, evaluation)

        recourse_values = np.empty(len(demands))
        shortages = np.empty(len(demands), dtype=bool)
        for index, demand in enumerate(demands):
            value, u_values = lp.solve(demand, shortage_variables)
            recourse_values[index] = value
            shortages[index] = np.any(u_values > SHORTAGE_TOL)
        if worst is not None and not np.isclose(recourse_values[0], worst.value, rtol=1e-9, atol=1e-7):
            raise RuntimeError("Worst-case demand did not reproduce the separation objective")
        total_costs = first_stage + recourse_values
        row.update(
            sample_count=len(total_costs), mean_total_cost=float(total_costs.mean()),
            std_total_cost=float(total_costs.std()), p95_total_cost=float(np.percentile(total_costs, 95)),
            shortage_frequency=float(shortages.mean()), evaluation_time=perf_counter() - started,
        )
        yield row


def evaluate_cell(
    instance: Instance, gamma_design: int, seed: int, y: ArrayLike, z: ArrayLike,
    evaluation: str, gamma_eval: int | None = None, *, time_limit: float = 600.0,
) -> dict:
    """Evaluate one independently resumable design and demand cell."""
    return next(evaluate_design(
        instance, gamma_design, seed, y, z, time_limit=time_limit,
        cells=((evaluation, gamma_eval),),
    ))


def enumerate_worst_case(
    instance: Instance, gamma_design: int, seed: int, y: ArrayLike, z: ArrayLike,
    gamma_eval: int, *, time_limit: float = 600.0,
) -> dict:
    """Find the worst fixed-design cost by solving LPs for maximal scenarios.

    The budget vertices are binary, and every smaller subset can be extended
    to the full budget. Nonnegative deviations and monotone recourse imply
    that this extension cannot reduce the cost.
    """
    started = perf_counter()
    if not isfinite(time_limit) or time_limit < 0:
        raise ValueError("time_limit must be a finite nonnegative number of seconds")
    gamma_eval = validate_gamma(gamma_eval)
    budget = min(gamma_eval, instance.J)
    row = _evaluation_row(instance, gamma_design, seed, "worst_case", gamma_eval)
    row.update(method="maximal_scenario_enumeration", enumerated_scenarios=0)
    if time_limit == 0:
        row.update(status="time_limit", evaluation_time=perf_counter() - started)
        return row

    _, first_stage, lp, shortage_variables = _fixed_recourse(instance, y, z)
    worst_cost = -np.inf
    worst_shortage = False
    for subset in combinations(range(instance.J), budget):
        if perf_counter() - started >= time_limit:
            row.update(status="time_limit", evaluation_time=perf_counter() - started)
            return row
        selected = list(subset)
        demand = instance.dbar.copy()
        demand[selected] += instance.dhat[selected]
        value, u_values = lp.solve(demand, shortage_variables)
        row["enumerated_scenarios"] += 1
        if value > worst_cost:
            worst_cost = value
            worst_shortage = np.any(u_values > SHORTAGE_TOL)

    total = first_stage + worst_cost
    row.update(
        sample_count=1, mean_total_cost=total, std_total_cost=0.0, p95_total_cost=total,
        shortage_frequency=float(worst_shortage), evaluation_time=perf_counter() - started,
    )
    return row
