"""Sparse Wasserstein event-wise affine newsvendor models.

See Wang and Delage's preprint, Eq. (1), Corollary 1 (10), and Appendix A
(18). We center each rule at its event sample, absorb the epigraph scalar
into the objective, and eliminate the three infinity-norm epigraphs.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class NewsInstance:
    """Wasserstein sample, zero-to-upper box, prices, and ordering budget."""

    samples: np.ndarray
    upper_demand: np.ndarray
    revenue: np.ndarray
    purchase: np.ndarray
    budget: float
    radius: float

    def __post_init__(self):
        samples = np.asarray(self.samples, dtype=float)
        if samples.ndim != 2 or not all(samples.shape):
            raise ValueError("samples must be a nonempty event-by-item matrix")
        object.__setattr__(self, "samples", samples)
        for name in ("upper_demand", "revenue", "purchase"):
            values = np.asarray(getattr(self, name), dtype=float)
            if values.shape != (self.n,) or np.any(values < 0) or not np.isfinite(values).all():
                raise ValueError(f"{name} must be a finite nonnegative item vector")
            object.__setattr__(self, name, values)
        if not np.isfinite(samples).all() or np.any(samples < 0) or np.any(samples > self.upper_demand):
            raise ValueError("every sample must lie in the declared demand box")
        if np.any(self.purchase <= 0) or not np.isfinite([self.budget, self.radius]).all() or min(self.budget, self.radius) < 0:
            raise ValueError("purchase prices must be positive and budget and radius finite and nonnegative")

    @property
    def n(self) -> int:
        return self.samples.shape[1]

    @property
    def N(self) -> int:
        return self.samples.shape[0]


@dataclass(frozen=True)
class Assortment:
    """First-stage listing, order links, optional cardinality, and shelf space.

    In the Phase A limiting configuration, keep the paper's budget equality
    and negative revenue normalization. Otherwise include purchase expense.
    """

    listing: np.ndarray
    space: np.ndarray
    shelf: float | None
    max_order: np.ndarray
    shortage: np.ndarray
    min_count: int | None = None
    max_count: int | None = None
    match_phase_a: bool = False


def generate_news_instance(n: int, N: int, seed: int, radius: float) -> NewsInstance:
    """Generate bounded uniform instances with the distributions in §5.1."""
    if n < 1 or N < 1:
        raise ValueError("n and N must be positive")
    rng = np.random.default_rng(seed)
    upper = rng.uniform(0, 100, size=n)
    samples = rng.uniform(0, upper, size=(N, n))
    revenue = rng.uniform(0, 5, size=n)
    return NewsInstance(samples, upper, revenue, np.ones(n), 50 * n, radius)


def load_news_instance(path: Path | str, *, radius: float, sample_count: int | None = None) -> NewsInstance:
    """Read the revenue, box and item-major demands in the reference files."""
    with Path(path).open(encoding="utf-8") as source:
        revenue = np.fromstring(source.readline(), sep=" ")
        upper = np.fromstring(source.readline(), sep=" ")
        # Some archives append separate out-of-sample draws after these item rows.
        samples = np.loadtxt(source, ndmin=2, max_rows=len(revenue)).T
    n = len(revenue)
    if samples.shape[1] != n:
        raise ValueError("one demand row per item is required in the instance file")
    if sample_count is not None:
        if not 1 <= sample_count <= len(samples):
            raise ValueError("sample_count must be positive and no larger than the file")
        samples = samples[:sample_count]
    return NewsInstance(samples, upper, revenue, np.ones(n), 50 * n, radius)


@dataclass(frozen=True)
class NewsModel:
    """Linear model in CSC, with aligned reduction and pricing metadata."""

    row_lower: np.ndarray
    row_upper: np.ndarray
    cost: np.ndarray
    lower: np.ndarray
    upper: np.ndarray
    starts: np.ndarray
    indices: np.ndarray
    values: np.ndarray
    initial_columns: np.ndarray
    column_groups: np.ndarray
    column_families: np.ndarray
    x: np.ndarray
    z: np.ndarray
    beta: int
    alpha: np.ndarray
    first_stage_rows: int
    x_rows: np.ndarray
    beta_rows: np.ndarray

    @property
    def full_columns(self) -> int:
        return len(self.cost)


def _extension_arrays(instance, extension):
    if extension is None:
        return np.zeros(instance.n), None
    arrays = []
    for name in ("listing", "space", "max_order", "shortage"):
        values = np.asarray(getattr(extension, name), dtype=float)
        if values.shape != (instance.n,) or np.any(values < 0) or not np.isfinite(values).all():
            raise ValueError(f"{name} must be a finite nonnegative item vector")
        arrays.append(values)
    if extension.shelf is not None and (not np.isfinite(extension.shelf) or extension.shelf < 0):
        raise ValueError("shelf must be finite and nonnegative")
    return arrays[-1], arrays


def _event_blocks(samples, upper, weight, penalty, alpha_weight):
    """Build translated copies of the event block in the centered Eq. (10)."""
    N, n = samples.shape
    square = n * n
    x_rows = np.arange(1 + 2 * n, 1 + 3 * n, dtype=np.int32)
    zero_rows = x_rows + n
    agg_plus = np.arange(1, n + 1, dtype=np.int32)
    agg_minus = agg_plus + n
    beta_rows = np.concatenate((agg_plus, agg_minus))
    dem_plus = np.arange(1 + 4 * n, 1 + 4 * n + square, dtype=np.int32).reshape(n, n)
    dem_minus = dem_plus + square
    nonneg_plus = dem_minus + square
    nonneg_minus = nonneg_plus + square
    row_count = 1 + 4 * n + 4 * square

    lower = np.full((N, row_count), -np.inf)
    high = np.full((N, row_count), np.inf)
    lower[:, 0] = samples @ penalty
    high[:, agg_plus] = -penalty
    high[:, agg_minus] = penalty
    lower[:, x_rows] = -samples
    lower[:, zero_rows] = 0
    eye = np.eye(n).ravel()
    lower[:, dem_plus.ravel()] = -eye
    lower[:, dem_minus.ravel()] = eye
    lower[:, nonneg_plus.ravel()] = 0
    lower[:, nonneg_minus.ravel()] = 0

    blocks, families = [], []

    def add(rows, coefficients, family=-2):
        location = np.column_stack(rows).astype(np.int32, copy=False)
        blocks.append((location, coefficients))
        families.append(np.broadcast_to(family, len(location)))

    add(([0],), (1,))
    add((np.zeros(n, dtype=np.int32), x_rows, zero_rows), (-weight, 1, 1))

    # Each radius slope belongs to all aggregate constraints and the holder's
    # pairwise support inequalities.
    r_rows = np.column_stack((np.broadcast_to(beta_rows, (n, 2 * n)),
                              dem_plus, dem_minus, nonneg_plus, nonneg_minus))
    blocks.append((r_rows, (*([weight] * (2 * n)), *([1] * (4 * n)))))
    families.append(np.full(n, -2))

    q_rows = (np.tile(agg_plus, n), np.tile(agg_minus, n), dem_plus.ravel(),
              dem_minus.ravel(), nonneg_plus.ravel(), nonneg_minus.ravel())
    b = np.repeat(weight, n)
    for sign in (1, -1):
        add(q_rows, (sign * b, -sign * b, sign, -sign, sign, -sign), -1)

    above = upper - samples
    below = samples
    add((np.zeros(n, dtype=np.int32), agg_plus, agg_minus), (-above, -1, 1), 0)
    add((np.zeros(n, dtype=np.int32), agg_plus, agg_minus), (-below, 1, -1), 1)
    above_by_item, below_by_item = np.tile(above, (1, n)), np.tile(below, (1, n))
    item = np.repeat(np.arange(n), n)
    for family, support_rows, slope_plus, slope_minus, sign, distances in (
        (0, x_rows, dem_plus, dem_minus, 1, above_by_item),
        (1, x_rows, dem_plus, dem_minus, -1, below_by_item),
        (2, zero_rows, nonneg_plus, nonneg_minus, 1, above_by_item),
        (3, zero_rows, nonneg_plus, nonneg_minus, -1, below_by_item),
    ):
        add((np.repeat(support_rows, n), slope_plus.ravel(), slope_minus.ravel()),
            (-distances, sign, -sign), 2 + family * n + item)

    local_indices = np.concatenate([rows.ravel() for rows, _ in blocks])
    lengths = np.concatenate([np.full(len(rows), rows.shape[1], dtype=np.int32) for rows, _ in blocks])
    local_families = np.concatenate(families).astype(np.int32)
    values = np.empty((N, len(local_indices)))
    offset = 0
    for rows, coefficients in blocks:
        end = offset + rows.size
        block_values = values[:, offset:end].reshape(N, len(rows), rows.shape[1])
        for j, coefficient in enumerate(coefficients):
            block_values[:, :, j] = coefficient
        offset = end

    offsets = row_count * np.arange(N, dtype=np.int32)
    indices = (local_indices + offsets[:, None]).ravel()
    row_x = (x_rows + offsets[:, None]).ravel()
    row_beta = (beta_rows + offsets[:, None]).ravel()
    cost = np.zeros((N, len(lengths)))
    cost[:, 0] = alpha_weight
    return (lower.ravel(), high.ravel(), cost.ravel(), np.tile(lengths, N), indices, values.ravel(),
            np.tile(local_families, N), row_x, row_beta, len(lengths))


def _events(instance, penalty, scenario=None):
    samples = instance.samples if scenario is None else instance.samples[[scenario]]
    weight = instance.revenue + penalty
    return _event_blocks(samples, instance.upper_demand, weight, penalty, 1 / instance.N)


def _starts(lengths):
    starts = np.empty(len(lengths) + 1, dtype=np.int32)
    starts[0] = 0
    np.cumsum(lengths, dtype=np.int32, out=starts[1:])
    return starts


def _pricing_metadata(families, event_columns, first_columns):
    initial_columns = np.flatnonzero(families == -2).astype(np.int32)
    repetitions = (len(families) - first_columns) // event_columns
    groups = np.r_[np.full(first_columns, -1, dtype=np.int32),
                   np.tile(np.arange(event_columns, dtype=np.int32), repetitions)]
    return initial_columns, groups


def build_master(instance: NewsInstance, *, extension: Assortment | None = None,
                 fixed: dict[int, int] | None = None, binary: bool = False) -> NewsModel:
    """Build the full Eq. (10) matrix and indices for the initial CG master.

    Assortment branch bounds touch only first-stage columns. The event-wise
    affine costs and candidate pricing column matrix stay the same.
    """
    del binary  # Integrality is applied with model.z when calling the solver.
    n, N = instance.n, instance.N
    penalty, extension_arrays = _extension_arrays(instance, extension)
    budgeted = extension is None or extension.match_phase_a
    if fixed and extension is None:
        raise ValueError("fixed assortment decisions require an assortment model")
    lower, upper = [], []

    def row(lo, hi):
        index = len(lower)
        lower.append(lo)
        upper.append(hi)
        return index

    budget_row = row(instance.budget, instance.budget) if budgeted else None
    shelf_row = count_row = link_rows = None
    if extension is not None:
        listing, space, max_order, _ = extension_arrays
        shelf_row = None if extension.shelf is None else row(-np.inf, extension.shelf)
        link_rows = [row(-np.inf, 0) for _ in range(n)]
        if extension.min_count is not None or extension.max_count is not None:
            lo = 0 if extension.min_count is None else extension.min_count
            hi = n if extension.max_count is None else extension.max_count
            if not 0 <= lo <= hi <= n:
                raise ValueError("invalid assortment cardinality bounds")
            count_row = row(lo, hi)

    first_rows = len(lower)
    el, eu, ec, lengths, indices, values, families, xr, br, n_event = _events(instance, penalty)
    xr, br = xr + first_rows, br + first_rows
    global_columns, global_values = [], []
    for i in range(n):
        x_rows, coefficients = [], []
        if budget_row is not None:
            x_rows.append(budget_row)
            coefficients.append(instance.purchase[i])
        if shelf_row is not None:
            x_rows.append(shelf_row)
            coefficients.append(space[i])
        if link_rows is not None:
            x_rows.append(link_rows[i])
            coefficients.append(1)
        global_columns.append(np.r_[x_rows, xr[i::n]].astype(np.int32, copy=False))
        global_values.append(np.r_[coefficients, -np.ones(N)])
    global_columns.append(br)
    global_values.append(-np.ones(len(br)))

    first_cost = np.r_[-instance.revenue - penalty, instance.radius]
    if not budgeted:
        first_cost[:n] += instance.purchase
    first_lower, first_upper = np.zeros(n + 1), np.full(n + 1, np.inf)
    if budgeted:
        first_upper[:n] = instance.budget / instance.purchase
    if extension is not None:
        for i in range(n):
            col_rows, coefficients = [link_rows[i]], [-max_order[i]]
            if count_row is not None:
                col_rows.append(count_row)
                coefficients.append(1)
            global_columns.append(np.asarray(col_rows, dtype=np.int32))
            global_values.append(np.asarray(coefficients))
        first_cost = np.r_[first_cost, listing]
        first_upper = np.r_[first_upper, np.ones(n)]
        first_lower = np.r_[first_lower, np.zeros(n)]
        for i, decision in (fixed or {}).items():
            if not 0 <= i < n or decision not in (0, 1):
                raise ValueError("fixed must map item indices to zero or one")
            first_lower[n + 1 + i] = first_upper[n + 1 + i] = decision

    first_columns = len(global_columns)
    families = np.r_[np.full(first_columns, -2, dtype=np.int32), families]
    initial, groups = _pricing_metadata(families, n_event, first_columns)
    return NewsModel(
        np.r_[lower, el], np.r_[upper, eu], np.r_[first_cost, ec], np.r_[first_lower, np.zeros(len(ec))],
        np.r_[first_upper, np.full(len(ec), np.inf)], _starts(np.r_[[len(col) for col in global_columns], lengths]),
        np.concatenate([*global_columns, indices + first_rows]), np.concatenate([*global_values, values]),
        initial, groups, families, np.arange(n), np.arange(n + 1, first_columns), n,
        first_columns + n_event * np.arange(N), first_rows, xr, br,
    )


def build_event(instance: NewsInstance, s: int, x, beta: float, *, extension: Assortment | None = None) -> NewsModel:
    """Build the event pricing LP (18) with x linked by lower and beta by upper RHSs."""
    penalty, _ = _extension_arrays(instance, extension)
    lower, upper, cost, lengths, indices, values, families, xr, br, n_event = _events(instance, penalty, s)
    lower[xr] += x
    upper[br] += beta
    initial, groups = _pricing_metadata(families, n_event, 0)
    absent = np.array([], dtype=int)
    return NewsModel(lower, upper, cost, np.zeros(len(cost)), np.full(len(cost), np.inf), _starts(lengths), indices,
                     values, initial, groups, families, absent, absent, -1, np.array([0]), 0, xr, br)
