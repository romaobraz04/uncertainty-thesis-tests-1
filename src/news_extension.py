"""Phase B instances and DR, SAA, and mean-demand assortment designs."""

from dataclasses import replace

import numpy as np

from .newsvendor import Assortment, _extension_arrays, build_master, generate_news_instance
from .newsvendor_branch import solve_branch_price, solve_rounding
from .newsvendor_cg import NewsSolveResult, _deadline, _remaining
from .solvers import profile_call, solve_sparse


TRAINING_BOX_FRACTION = 0.9
LISTING_COST_RANGE = (0.5, 2.0)
SPACE_REQUIREMENT_RANGE = (0.8, 1.2)
BASE_SHORTAGE_RANGE = (0.25, 1.25)
EXTENSION_STREAM = 745


def make_extension(n, N, seed, radius, tightness, penalty_scale=1.0):
    """Keep the paper's box and uniform family, with training on a strict sub-box."""
    if not np.isfinite([tightness, penalty_scale]).all() or min(tightness, penalty_scale) < 0:
        raise ValueError("tightness and penalty_scale must be finite and nonnegative")
    instance = generate_news_instance(n, N, seed, radius)
    instance = replace(instance, samples=TRAINING_BOX_FRACTION * instance.samples)
    rng = np.random.default_rng(np.random.SeedSequence([seed, n, EXTENSION_STREAM]))
    listing = rng.uniform(*LISTING_COST_RANGE, size=n)
    space = rng.uniform(*SPACE_REQUIREMENT_RANGE, size=n)
    shortage = penalty_scale * rng.uniform(*BASE_SHORTAGE_RANGE, size=n)
    shelf = tightness * (space @ instance.samples.mean(axis=0))
    return instance, Assortment(listing, space, shelf, instance.upper_demand, shortage)


def solve_extension(instance, ext, method, *, time_limit=None):
    """Dispatch the monolithic DR MIP, rounding, or branch-and-price."""
    if method == "B1":
        return solve_rounding(instance, ext, time_limit=time_limit)
    if method == "B2":
        return solve_branch_price(instance, ext, time_limit=time_limit)
    if method != "B0":
        raise ValueError("method must be B0, B1 or B2")
    deadline = _deadline(time_limit)
    with profile_call("model_build"):
        model = build_master(instance, extension=ext)
    result = solve_sparse(
        model.cost, model.lower, model.upper, model.row_lower, model.row_upper,
        model.starts, model.indices, model.values, integer_columns=model.z,
        time_limit=_remaining(deadline), role="monolithic_mip",
    )
    return NewsSolveResult(
        status=result.status, objective=result.objective, best_bound=result.best_bound,
        x=None if result.primal is None else result.primal[model.x],
        z=None if result.primal is None else result.primal[model.z],
        beta=None if result.primal is None else float(result.primal[model.beta]),
        iterations=result.iterations, columns=model.full_columns, full_columns=model.full_columns, nodes=result.nodes,
    )


def _saa_matrix(instance, ext, demands):
    """Use sold quantities to express exact sample-average or mean-demand loss."""
    _, arrays = _extension_arrays(instance, ext)
    listing, space, max_order, shortage = arrays
    n, N = instance.n, len(demands)
    row_lower, row_upper = [-np.inf] * n, [0.0] * n

    def row(lower, upper):
        index = len(row_lower)
        row_lower.append(lower)
        row_upper.append(upper)
        return index

    shelf_row = None if ext.shelf is None else row(-np.inf, ext.shelf)
    budget_row = row(instance.budget, instance.budget) if ext.match_phase_a else None
    count_row = None
    if ext.min_count is not None or ext.max_count is not None:
        lo = 0 if ext.min_count is None else ext.min_count
        hi = n if ext.max_count is None else ext.max_count
        if not 0 <= lo <= hi <= n:
            raise ValueError("invalid assortment cardinality bounds")
        count_row = row(lo, hi)
    sales_start = len(row_lower)
    sales_rows = np.arange(sales_start, sales_start + N * n, dtype=np.int32)
    row_lower = np.r_[row_lower, np.full(N * n, -np.inf)]
    row_upper = np.r_[row_upper, np.zeros(N * n)]

    # Each item's orders cover sales in every demand scenario. Each listing
    # participates only in the order link and optional assortment count.
    row_parts, value_parts, lengths = [], [], []
    for i in range(n):
        entries, coefficients = [i], [1.0]
        if shelf_row is not None:
            entries.append(shelf_row)
            coefficients.append(space[i])
        if budget_row is not None:
            entries.append(budget_row)
            coefficients.append(instance.purchase[i])
        row_parts.append(np.r_[entries, sales_rows[i::n]])
        value_parts.append(np.r_[coefficients, -np.ones(N)])
        lengths.append(len(entries) + N)
    for i in range(n):
        entries, coefficients = [i], [-max_order[i]]
        if count_row is not None:
            entries.append(count_row)
            coefficients.append(1.0)
        row_parts.append(np.asarray(entries))
        value_parts.append(np.asarray(coefficients))
        lengths.append(len(entries))

    cost = np.r_[np.zeros(n) if ext.match_phase_a else instance.purchase, listing,
                 np.tile(-(instance.revenue + shortage) / N, N)]
    lower = np.zeros(len(cost))
    upper = np.r_[max_order, np.ones(n), demands.ravel()]
    starts = np.r_[0, np.cumsum(np.r_[lengths, np.ones(N * n, dtype=np.int32)])]
    indices = np.concatenate([*row_parts, sales_rows]).astype(np.int32)
    coefficients = np.concatenate([*value_parts, np.ones(N * n)])
    return (cost, lower, upper, row_lower, row_upper, starts, indices, coefficients,
            float(demands.mean(axis=0) @ shortage))


def solve_saa(instance, ext, *, time_limit=None, mean_only=False):
    """Solve the empirical or mean-demand assortment MIP with physical recourse."""
    deadline = _deadline(time_limit)
    demands = instance.samples.mean(axis=0, keepdims=True) if mean_only else instance.samples
    n = instance.n
    with profile_call("model_build"):
        *matrix, constant = _saa_matrix(instance, ext, demands)
    result = solve_sparse(*matrix, integer_columns=np.arange(n, 2 * n), time_limit=_remaining(deadline),
                          role="mean_demand_mip" if mean_only else "saa_mip")
    return NewsSolveResult(
        status=result.status, objective=None if result.objective is None else result.objective + constant,
        best_bound=None if result.best_bound is None else result.best_bound + constant,
        x=None if result.primal is None else result.primal[:n],
        z=None if result.primal is None else result.primal[n:2 * n], iterations=result.iterations,
        columns=len(matrix[0]), full_columns=len(matrix[0]), nodes=result.nodes,
    )
