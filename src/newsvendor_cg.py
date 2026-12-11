"""Sparse column generation for the Wang–Delage Wasserstein LDR LP."""

from dataclasses import dataclass
from math import isfinite
from time import perf_counter

import numpy as np

from .solvers import profile_call, solve_sparse


PRICING_TOLERANCE = 1e-8
KKT_SUPPORT_TOLERANCE = 1e-8
STAGNATION_TOLERANCE = 1e-10


@dataclass(frozen=True)
class NewsSolveResult:
    """A returned design and its certificate, if one was obtained."""

    status: str
    objective: float | None = None
    best_bound: float | None = None
    x: np.ndarray | None = None
    z: np.ndarray | None = None
    iterations: int = 0
    columns: int = 0
    full_columns: int = 0
    active_columns: np.ndarray | None = None
    beta: float | None = None
    nodes: int = 0


def _deadline(time_limit):
    if time_limit is None:
        return None
    if not isfinite(time_limit) or time_limit < 0:
        raise ValueError("time_limit must be finite and nonnegative")
    return perf_counter() + time_limit


def _remaining(deadline):
    return None if deadline is None else max(0.0, deadline - perf_counter())


def _solve_columns(model, columns, deadline, method, role):
    """Solve the restricted CSC matrix with all original rows in place."""
    with profile_call("model_build"):
        if len(columns) == len(model.cost):
            starts, rows, values = model.starts, model.indices, model.values
        else:
            entries = np.diff(model.starts)[columns]
            starts = np.r_[0, np.cumsum(entries)]
            offsets = np.repeat(model.starts[columns] - starts[:-1], entries)
            picks = np.arange(starts[-1]) + offsets
            rows, values = model.indices[picks], model.values[picks]
    return solve_sparse(
        model.cost[columns], model.lower[columns], model.upper[columns],
        model.row_lower, model.row_upper, starts, rows, values,
        time_limit=_remaining(deadline), method=method, role=role,
    )


def _reduced_costs(model, dual):
    """Compute Eq. (13b) row-dual products for all columns, including omissions."""
    result = model.cost.copy()
    nonempty = np.flatnonzero(np.diff(model.starts))
    if nonempty.size:
        entries = model.values * dual[model.indices]
        result[nonempty] -= np.add.reduceat(entries, model.starts[nonempty])
    return result


def _new_columns(model, present, reduced, strategic):
    """Apply the coordinate-wise multiple-pricing rule of Sec. 4.1."""
    violators = np.flatnonzero(~present & (reduced < -PRICING_TOLERANCE))
    if not strategic or not violators.size:
        return violators
    families = model.column_families[violators]
    q_columns = violators[families < 0]
    eta = violators[families >= 0]
    eta_families = model.column_families[eta]
    order = np.lexsort((eta, reduced[eta], eta_families))
    sorted_families = eta_families[order]
    first = np.r_[True, sorted_families[1:] != sorted_families[:-1]][:len(eta)]
    eta_winners = eta[order[first]]
    groups = model.column_groups[np.r_[q_columns, eta_winners]]
    return np.flatnonzero(~present & np.isin(model.column_groups, groups))


def _dual_certificate(model, x, deadline):
    """Solve Eq. (17), with KKT signs for implicit slacks and bounded variables."""
    with profile_call("model_build"):
        lengths = np.diff(model.starts)
        col_ids = np.repeat(np.arange(len(model.cost), dtype=np.int32), lengths)
        activity = np.bincount(model.indices, model.values * x[col_ids], minlength=len(model.row_lower))
        tolerance = KKT_SUPPORT_TOLERANCE
        lower_active = activity <= model.row_lower + tolerance
        upper_active = activity >= model.row_upper - tolerance
        dual_lower = np.where(upper_active, -np.inf, 0.0)
        dual_upper = np.where(lower_active, np.inf, 0.0)

        # A lower-bound variable imposes A_j^T y <= c_j. An interior
        # variable also imposes the reverse inequality. A fixed variable
        # imposes neither because both bound multipliers are available.
        reduced_lower = np.where(x > model.lower + tolerance, model.cost, -np.inf)
        reduced_upper = np.where(x < model.upper - tolerance, model.cost, np.inf)
        order = np.argsort(model.indices, kind="stable")
        starts = np.r_[0, np.cumsum(np.bincount(model.indices, minlength=len(model.row_lower)))]
    answer = solve_sparse(
        np.zeros(len(model.row_lower)), dual_lower, dual_upper, reduced_lower, reduced_upper,
        starts, col_ids[order], model.values[order], time_limit=_remaining(deadline), role="pricing_kkt",
    )
    return answer.status == "optimal"


def solve_cg(model, *, time_limit=None, warm_columns=None, method=None, kkt="stall", strategic=True):
    """Solve a full model via restricted LPs, multiple pricing and optional KKT tests."""
    if kkt not in {"stall", "always", "never"}:
        raise ValueError("kkt must be stall, always or never")
    deadline = _deadline(time_limit)
    present = np.zeros(len(model.cost), dtype=bool)
    present[model.initial_columns] = True
    if warm_columns is not None:
        present[warm_columns] = True
    previous_objective, solution, objective = None, None, None
    iterations = 0
    status = "time_limit"
    while _remaining(deadline) != 0:
        columns = np.flatnonzero(present)
        answer = _solve_columns(model, columns, deadline, method, "restricted_master")
        iterations += 1
        status = answer.status
        if status != "optimal":
            break
        objective = float(answer.objective)
        solution = np.zeros(len(model.cost))
        solution[columns] = answer.primal
        with profile_call("pricing_reduced_cost"):
            reduced = _reduced_costs(model, answer.row_duals)
            entering = _new_columns(model, present, reduced, strategic)
        if not len(entering):
            break
        stalled = previous_objective is not None and abs(objective - previous_objective) <= (
            STAGNATION_TOLERANCE * max(1.0, abs(objective))
        )
        if (kkt == "always" or (kkt == "stall" and stalled)) and _remaining(deadline) != 0:
            if _dual_certificate(model, solution, deadline):
                break
        previous_objective = objective
        present[entering] = True
        status = "time_limit"

    terminal_columns = np.flatnonzero(present)
    return NewsSolveResult(
        status=status, objective=objective, best_bound=objective if status == "optimal" else None,
        x=None if solution is None else solution[model.x], z=None if solution is None else solution[model.z],
        beta=None if solution is None else float(solution[model.beta]), iterations=iterations,
        columns=len(terminal_columns), full_columns=len(model.cost), active_columns=terminal_columns,
    )
