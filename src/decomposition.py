"""Shared solve loop, bounds, and iteration logs for Benders and C&CG."""

import logging
from dataclasses import dataclass
from math import isfinite
from time import perf_counter
from typing import Literal

import numpy as np
import pulp

from .instance import Instance, validate_gamma
from .master import Master
from .separation import separate
from .solvers import TimeLimitReached, objective_bound, solve


RELATIVE_GAP = 1e-6
LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class IterationLog:
    """Bounds, solve times in seconds, and dimensions of the master just solved."""

    iteration: int
    lb: float
    ub: float
    master_time: float
    separation_time: float
    master_rows: int
    master_cols: int


@dataclass(frozen=True)
class DecompositionResult:
    """Best evaluated design, certified bounds, and solve history.

    A time limit returns the best available feasible design. C&CG's scenario
    count includes the nominal block. A timed-out iteration appears in history
    if either solve was attempted.
    """

    value: float
    y: np.ndarray
    z: np.ndarray
    iterations: int
    total_time: float
    master_time: float
    separation_time: float
    status: Literal["converged", "time_limit"]
    gap: float
    lower_bound: float
    upper_bound: float
    num_cuts: int
    num_scenarios: int
    final_master_rows: int
    final_master_cols: int
    history: tuple[IterationLog, ...]


@dataclass(frozen=True)
class _Incumbent:
    value: float
    upper_bound: float
    y: np.ndarray
    z: np.ndarray


def _closed_design(instance: Instance, gamma: int) -> _Incumbent:
    """Use the analytically evaluated all-closed design before a successful separation."""
    deviations = np.sort(instance.dhat * instance.p)[instance.J - gamma:]
    value = float(instance.p @ instance.dbar + deviations.sum())
    return _Incumbent(value, value, np.zeros(instance.I, dtype=int), np.zeros(instance.I))


def _gap(lb: float, ub: float) -> float:
    return max(0.0, ub - lb) / max(1.0, abs(ub))


def _solve_decomposition(
    instance: Instance, gamma: int, *, use_scenarios: bool, time_limit: float | None
) -> DecompositionResult:
    """Run the common algorithm with either scenario blocks or single dual cuts."""
    start = perf_counter()
    gamma = min(validate_gamma(gamma), instance.J)
    if time_limit is not None and (not isfinite(time_limit) or time_limit < 0):
        raise ValueError("time_limit must be a finite nonnegative number of seconds")

    def remaining() -> float | None:
        return None if time_limit is None else max(0.0, time_limit - (perf_counter() - start))

    history = []
    cuts = set()
    scenarios = set()
    incumbent = None
    lb = 0.0
    status = "time_limit"
    name = "ccg" if use_scenarios else "benders"
    master = None
    if remaining() != 0:
        master = Master(instance, name)
        if use_scenarios:
            master.add_scenario(instance.dbar, "s0")
            scenarios.add((0,) * instance.J)

    while master is not None and remaining() != 0:
        rows = master.problem.numConstraints()
        cols = len(master.problem.variables())
        master_start = perf_counter()
        separation_start = None
        worst = None
        try:
            master_value = solve(master.problem, time_limit=remaining())
            lb = max(lb, min(master_value, objective_bound(master.problem, master_value)))
            y, z = master.decisions()
            separation_start = perf_counter()
            worst = separate(instance, z, gamma, time_limit=remaining())
        except TimeLimitReached as timeout:
            if separation_start is None and timeout.bound is not None:
                lb = max(lb, timeout.bound)

        end = perf_counter()
        if worst is not None:
            first_stage = float(instance.f @ y + instance.a @ z)
            ub = first_stage + max(worst.value, worst.upper_bound)
            if incumbent is None or ub < incumbent.upper_bound:
                incumbent = _Incumbent(first_stage + worst.value, ub, y, z)
        if incumbent is None:
            incumbent = _closed_design(instance, gamma)

        master_end = end if separation_start is None else separation_start
        log = IterationLog(
            len(history) + 1, lb, incumbent.upper_bound,
            master_end - master_start, end - master_end, rows, cols,
        )
        history.append(log)
        LOGGER.info("%s iteration %d LB=%.12g UB=%.12g master=%.6fs separation=%.6fs rows=%d cols=%d",
                    name, log.iteration, log.lb, log.ub, log.master_time, log.separation_time,
                    log.master_rows, log.master_cols)
        if worst is None:
            break

        scenario = tuple(worst.g)
        repeated_scenario = scenario in scenarios
        gap = _gap(lb, incumbent.upper_bound)
        if repeated_scenario and gap > RELATIVE_GAP:
            raise RuntimeError("Bounds disagree with the repeated C&CG scenario certificate")
        if repeated_scenario or gap <= RELATIVE_GAP:
            status = "converged"
            break
        if remaining() == 0:
            break

        demand = instance.demand(worst.g)
        if use_scenarios:
            master.add_scenario(demand, f"s{len(scenarios)}")
            scenarios.add(scenario)
        else:
            # A previous scenario can yield a distinct supporting cut at this capacity.
            cut = (float(demand @ worst.pi), tuple(worst.mu))
            if cut in cuts:
                raise RuntimeError("A repeated Benders cut left an uncertified gap")
            intercept, multipliers = cut
            master.problem += master.eta >= intercept - pulp.lpDot(multipliers, master.z)
            cuts.add(cut)

    if incumbent is None:
        incumbent = _closed_design(instance, gamma)
    final_rows = 0 if master is None else master.problem.numConstraints()
    final_cols = 0 if master is None else len(master.problem.variables())
    return DecompositionResult(
        incumbent.value, incumbent.y, incumbent.z, len(history), perf_counter() - start,
        sum(log.master_time for log in history), sum(log.separation_time for log in history),
        status, _gap(lb, incumbent.upper_bound), lb, incumbent.upper_bound,
        len(cuts), len(scenarios), final_rows, final_cols, tuple(history),
    )
