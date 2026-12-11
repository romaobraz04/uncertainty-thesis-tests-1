"""Exact column-and-constraint generation on explicit finite demand sets."""

from dataclasses import dataclass
from math import isfinite
from time import perf_counter
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .decomposition import RELATIVE_GAP, IterationLog, _gap
from .instance import Instance
from .master import Master
from .robustness_experiment import _fixed_recourse
from .solvers import TimeLimitReached, objective_bound, solve


@dataclass(frozen=True)
class FiniteEvaluation:
    """Worst-case cost of a fixed design and its maximizing row index."""

    value: float
    recourse_value: float
    scenario_index: int


@dataclass(frozen=True)
class FiniteCcgResult:
    """Best fully priced design, certified bounds, and retained scenario indices."""

    value: float
    y: NDArray[np.int_]
    z: NDArray[np.float64]
    lower_bound: float
    upper_bound: float
    status: Literal["converged", "time_limit"]
    gap: float
    total_time: float
    master_time: float
    separation_time: float
    iterations: int
    active_indices: tuple[int, ...]
    scenario_index: int
    history: tuple[IterationLog, ...]


def _demand_matrix(instance: Instance, demands: ArrayLike) -> NDArray[np.float64]:
    scenarios = np.asarray(demands, dtype=float)
    if scenarios.ndim != 2 or not scenarios.shape[0] or scenarios.shape[1] != instance.J:
        raise ValueError(f"demands must contain at least one row of length {instance.J}")
    if not np.isfinite(scenarios).all() or np.any(scenarios < 0):
        raise ValueError("demands must be finite and nonnegative")
    return scenarios


def _deadline(start: float, time_limit: float | None) -> float | None:
    if time_limit is None:
        return None
    if not isfinite(time_limit) or time_limit < 0:
        raise ValueError("time_limit must be a finite nonnegative number of seconds")
    return start + time_limit


def _remaining(deadline: float | None) -> float | None:
    return None if deadline is None else max(0.0, deadline - perf_counter())


def _evaluate(
    instance: Instance, y: ArrayLike, z: ArrayLike, scenarios: NDArray[np.float64],
    deadline: float | None,
) -> FiniteEvaluation:
    if _remaining(deadline) == 0:
        raise TimeLimitReached("finite_separation")
    _, first_stage, lp, _ = _fixed_recourse(instance, y, z)
    worst_value, worst_index = -np.inf, 0
    for index, demand in enumerate(scenarios):
        if _remaining(deadline) == 0:
            raise TimeLimitReached("finite_separation")
        value, _ = lp.solve(demand)
        if value > worst_value:
            worst_value, worst_index = value, index
    return FiniteEvaluation(first_stage + worst_value, worst_value, worst_index)


def evaluate_finite(
    instance: Instance, y: ArrayLike, z: ArrayLike, demands: ArrayLike, *,
    time_limit: float | None = None,
) -> FiniteEvaluation:
    """Price every demand row at a fixed design and return their worst cost."""
    deadline = _deadline(perf_counter(), time_limit)
    return _evaluate(instance, y, z, _demand_matrix(instance, demands), deadline)


def solve_finite_ccg(
    instance: Instance, demands: ArrayLike, *, time_limit: float | None = None,
) -> FiniteCcgResult:
    """Minimize worst-case total cost, using the first sampled row to start the master."""
    start = perf_counter()
    deadline = _deadline(start, time_limit)
    scenarios = _demand_matrix(instance, demands)
    closed_values = scenarios @ instance.p
    best_index = int(np.argmax(closed_values))
    ub = float(closed_values[best_index])
    best_y, best_z = np.zeros(instance.I, dtype=int), np.zeros(instance.I)
    lb = 0.0
    status = "time_limit"
    active: list[int] = []
    history: list[IterationLog] = []

    if _remaining(deadline) != 0:
        master = Master(instance, "finite_ccg")
        master.add_scenario(scenarios[0], "s0")
        active.append(0)
        while _remaining(deadline) != 0:
            rows, cols = master.problem.numConstraints(), len(master.problem.variables())
            master_start = perf_counter()
            separation_start = None
            worst = None
            try:
                master_value = solve(master.problem, time_limit=_remaining(deadline))
                lb = max(lb, min(master_value, objective_bound(master.problem, master_value)))
                y, z = master.decisions()
                separation_start = perf_counter()
                worst = _evaluate(instance, y, z, scenarios, deadline)
            except TimeLimitReached as timeout:
                if separation_start is None and timeout.bound is not None:
                    lb = max(lb, timeout.bound)

            end = perf_counter()
            master_end = end if separation_start is None else separation_start
            if worst is not None and worst.value < ub:
                ub, best_y, best_z, best_index = worst.value, y, z, worst.scenario_index
            history.append(IterationLog(len(history) + 1, lb, ub, master_end - master_start,
                                        end - master_end, rows, cols))
            if worst is None:
                break

            tolerance = RELATIVE_GAP * max(1.0, abs(ub))
            if lb > ub + tolerance:
                raise RuntimeError("Bounds disagree in finite-set C&CG")
            if _gap(lb, ub) <= RELATIVE_GAP:
                status = "converged"
                break
            index = worst.scenario_index
            if index in active:
                raise RuntimeError("Repeated finite scenario without a converged bound gap")
            if _remaining(deadline) == 0:
                break
            master.add_scenario(scenarios[index], f"s{len(active)}")
            active.append(index)

    return FiniteCcgResult(
        value=ub, y=best_y, z=best_z, lower_bound=lb, upper_bound=ub, status=status,
        gap=_gap(lb, ub), total_time=perf_counter() - start,
        master_time=sum(row.master_time for row in history),
        separation_time=sum(row.separation_time for row in history), iterations=len(history),
        active_indices=tuple(active), scenario_index=best_index, history=tuple(history),
    )
