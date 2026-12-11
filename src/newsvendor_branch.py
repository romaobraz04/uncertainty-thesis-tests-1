"""Assortment rounding and best-first branch-and-price with shared columns."""

from dataclasses import replace
from heapq import heappop, heappush
from itertools import count

import numpy as np

from .newsvendor import build_master
from .newsvendor_cg import NewsSolveResult, _deadline, _remaining, solve_cg
from .solvers import profile_call


BRANCH_RELATIVE_GAP = 1e-9
INTEGRAL_TOLERANCE = 1e-9
NODE_LIMIT = 10_000


def _model(instance, extension):
    with profile_call("model_build"):
        return build_master(instance, extension=extension)


def _apply_bounds(model, fixed):
    """Change assortment bounds while sharing the entire pricing matrix."""
    if not fixed:
        return model
    with profile_call("model_build"):
        lower, upper = model.lower.copy(), model.upper.copy()
        for item, value in fixed:
            lower[model.z[item]] = upper[model.z[item]] = value
    return replace(model, lower=lower, upper=upper)


def _round(z, extension):
    """Round the LP scores and enforce the optional assortment cardinality."""
    lower = 0 if extension.min_count is None else extension.min_count
    upper = len(z) if extension.max_count is None else extension.max_count
    size = int(np.clip(np.count_nonzero(z >= 0.5), lower, upper))
    ranked = np.argsort(-z, kind="stable")
    rounded = np.zeros(len(z), dtype=int)
    rounded[ranked[:size]] = 1
    return tuple(enumerate(rounded))


def solve_rounding(instance, extension, *, time_limit=None, method=None):
    """Solve the LP by CG, then round the assortment and re-resolve by CG."""
    deadline = _deadline(time_limit)
    model = _model(instance, extension)
    relaxed = solve_cg(model, time_limit=_remaining(deadline), method=method)
    if relaxed.status != "optimal":
        return replace(relaxed, objective=None, x=None, z=None, beta=None)
    fixed = _apply_bounds(model, _round(relaxed.z, extension))
    design = solve_cg(fixed, time_limit=_remaining(deadline), warm_columns=relaxed.active_columns, method=method)
    status = {"optimal": "heuristic", "infeasible": "infeasible_rounding"}.get(design.status, design.status)
    return replace(design, status=status, best_bound=relaxed.objective,
                   iterations=relaxed.iterations + design.iterations)


def solve_branch_price(instance, extension, *, time_limit=None, node_limit=NODE_LIMIT, method=None):
    """Branch on fractional z, price each node LP and share its columns with other nodes."""
    if node_limit is not None and node_limit < 1:
        raise ValueError("node_limit must be positive")
    deadline = _deadline(time_limit)
    model = _model(instance, extension)
    known_columns = model.initial_columns
    # Relax all positive objective terms and replace order links by their M bounds.
    root_bound = float(np.minimum(model.cost[model.x], 0) @ np.asarray(extension.max_order))
    sequence = count()
    queue = [(root_bound, next(sequence), ())]
    incumbent = None
    iterations = nodes = 0
    status = "optimal"
    closed_bound = np.inf
    while queue:
        if _remaining(deadline) == 0:
            status = "time_limit"
            break
        if node_limit is not None and nodes >= node_limit:
            status = "node_limit"
            break
        inherited, index, fixed = heappop(queue)
        if incumbent is not None and inherited >= incumbent.objective - (
            BRANCH_RELATIVE_GAP * max(1.0, abs(incumbent.objective))
        ):
            closed_bound = min(closed_bound, inherited)
            continue
        relaxed = solve_cg(_apply_bounds(model, fixed), time_limit=_remaining(deadline),
                           warm_columns=known_columns, method=method)
        nodes += 1
        iterations += relaxed.iterations
        known_columns = np.union1d(known_columns, relaxed.active_columns)
        if relaxed.status == "infeasible":
            continue
        if relaxed.status != "optimal":
            heappush(queue, (inherited, index, fixed))
            status = relaxed.status
            break
        lower = relaxed.best_bound
        if incumbent is not None and lower >= incumbent.objective - (
            BRANCH_RELATIVE_GAP * max(1.0, abs(incumbent.objective))
        ):
            closed_bound = min(closed_bound, lower)
            continue
        rounded = np.rint(relaxed.z).astype(int)
        fractionality = np.abs(relaxed.z - rounded)
        item = int(np.argmax(fractionality))
        if fractionality[item] <= INTEGRAL_TOLERANCE:
            if np.array_equal(relaxed.z, rounded):
                candidate = relaxed
            else:
                exact = _apply_bounds(model, tuple(enumerate(rounded)))
                candidate = solve_cg(exact, time_limit=_remaining(deadline), warm_columns=known_columns, method=method)
                iterations += candidate.iterations
                known_columns = np.union1d(known_columns, candidate.active_columns)
            if candidate.status == "optimal":
                closed_bound = min(closed_bound, lower)
                if incumbent is None or candidate.objective < incumbent.objective:
                    incumbent = candidate
            else:
                heappush(queue, (lower, index, fixed))
                status = "numerical_integrality" if candidate.status == "infeasible" else candidate.status
                break
        else:
            if nodes == 1 and _remaining(deadline) != 0:
                rounded = _apply_bounds(model, _round(relaxed.z, extension))
                candidate = solve_cg(rounded, time_limit=_remaining(deadline),
                                     warm_columns=known_columns, method=method)
                iterations += candidate.iterations
                known_columns = np.union1d(known_columns, candidate.active_columns)
                if candidate.objective is not None:
                    incumbent = candidate
            for value in (0, 1):
                heappush(queue, (lower, next(sequence), (*fixed, (item, value))))

    if status == "optimal" and incumbent is None:
        status = "infeasible"
    objective = None if incumbent is None else incumbent.objective
    open_bound = queue[0][0] if queue else np.inf
    bound = min(closed_bound, open_bound, objective if objective is not None else np.inf)
    return NewsSolveResult(
        status=status, objective=objective, best_bound=float(bound) if np.isfinite(bound) else None,
        x=None if incumbent is None else incumbent.x, z=None if incumbent is None else incumbent.z,
        beta=None if incumbent is None else incumbent.beta, iterations=iterations,
        columns=len(known_columns), full_columns=len(model.cost), active_columns=known_columns, nodes=nodes,
    )
