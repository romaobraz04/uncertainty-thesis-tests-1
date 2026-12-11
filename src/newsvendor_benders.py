"""Multicut Benders for the paper's Wasserstein LP, Appendix A (18)–(21)."""

import numpy as np

from .newsvendor import build_event
from .newsvendor_cg import NewsSolveResult, PRICING_TOLERANCE, _deadline, _remaining
from .solvers import profile_call, solve_sparse


BENDERS_RELATIVE_GAP = 1e-8


def _master(instance, cuts, deadline, method):
    n, N = instance.n, instance.N
    with profile_call("model_build"):
        cost = np.r_[-instance.revenue, instance.radius, np.ones(N)]
        row_lower = np.array([instance.budget, *(cut[1] for cut in cuts)], dtype=float)
        row_upper = np.r_[instance.budget, np.full(len(cuts), np.inf)]
        row_parts = [np.zeros(n, dtype=np.int32)]
        col_parts = [np.arange(n, dtype=np.int32)]
        values = [instance.purchase]
        for row, (s, _, slope) in enumerate(cuts, start=1):
            row_parts.append(np.full(n + 2, row, dtype=np.int32))
            col_parts.append(np.r_[np.arange(n + 1), n + 1 + s])
            values.append(np.r_[-slope, 1.0])
        rows, columns, coefficients = map(np.concatenate, (row_parts, col_parts, values))
        keep = coefficients != 0
        rows, columns, coefficients = rows[keep], columns[keep], coefficients[keep]
        order = np.argsort(columns, kind="stable")
        starts = np.r_[0, np.cumsum(np.bincount(columns, minlength=len(cost)))]
    return solve_sparse(
        cost, np.zeros(len(cost)), np.full(len(cost), np.inf), row_lower, row_upper,
        starts, rows[order], coefficients[order], time_limit=_remaining(deadline), method=method,
        role="benders_master",
    )


def _event_at(event, x, beta, deadline, method):
    """Shift the order and transport-multiplier RHS terms in Eq. (18)."""
    with profile_call("model_build"):
        lower = event.row_lower.copy()
        lower[event.x_rows] += x
        upper = event.row_upper.copy()
        upper[event.beta_rows] += beta
    return solve_sparse(
        event.cost, event.lower, event.upper, lower, upper, event.starts, event.indices,
        event.values, time_limit=_remaining(deadline), method=method, role="pricing_benders_event",
    )


def solve_benders(instance, *, extension=None, time_limit=None, method=None):
    """Solve the Phase A LP with one cut per violated event and valid LB/UB."""
    if extension is not None:
        raise ValueError("Appendix A Benders is implemented for Phase A")
    deadline = _deadline(time_limit)
    events = []
    initial_order = np.zeros(instance.n)
    with profile_call("model_build"):
        for s in range(instance.N):
            if _remaining(deadline) == 0:
                break
            events.append(build_event(instance, s, initial_order, 0.0))
    full_columns = instance.n + 1 + sum(len(event.cost) for event in events) if len(events) == instance.N else 0
    cuts, iterations = [], 0
    lb = ub = best_x = best_beta = None
    status = "time_limit"
    while len(events) == instance.N and _remaining(deadline) != 0:
        master = _master(instance, cuts, deadline, method)
        iterations += 1
        status = master.status
        if status != "optimal":
            break
        lb = float(master.objective) if lb is None else max(lb, float(master.objective))
        x, beta = master.primal[:instance.n], float(master.primal[instance.n])
        point = np.r_[x, beta]
        rho = master.primal[instance.n + 1:]
        candidate = float(-instance.revenue @ x + instance.radius * beta)
        new_cuts = []
        for s, event in enumerate(events):
            recourse = _event_at(event, x, beta, deadline, method)
            if recourse.status != "optimal":
                status = recourse.status
                break
            h = float(recourse.objective)
            candidate += h
            if h - rho[s] > PRICING_TOLERANCE:
                slopes = np.r_[recourse.row_duals[event.x_rows], np.sum(recourse.row_duals[event.beta_rows])]
                new_cuts.append((s, h - slopes @ point, slopes))
        if status != "optimal":
            break
        if ub is None or candidate < ub:
            ub, best_x, best_beta = candidate, x.copy(), beta
        tolerance = BENDERS_RELATIVE_GAP * max(1.0, abs(ub))
        if lb > ub + tolerance:
            status = "numerical_gap"
            break
        if ub - lb <= tolerance:
            lb = min(lb, ub)
            break
        if not new_cuts:
            status = "numerical_gap"
            break
        cuts.extend(new_cuts)
        status = "time_limit"

    return NewsSolveResult(
        status=status, objective=ub, best_bound=lb, x=best_x, z=None, iterations=iterations,
        columns=instance.n + 1 + instance.N, full_columns=full_columns, beta=best_beta,
    )
