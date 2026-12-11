"""Independent checks of the Wasserstein LDR matrix and assortment limits."""

from dataclasses import replace
from itertools import product

import numpy as np
import pulp
import pytest

from src.newsvendor import Assortment, NewsInstance, build_event, build_master, generate_news_instance
from src.newsvendor_benders import solve_benders
from src.newsvendor_branch import solve_branch_price, solve_rounding
from src.newsvendor_cg import solve_cg
from src.solvers import solve, solve_sparse


def direct(model, *, binary=False):
    return solve_sparse(model.cost, model.lower, model.upper, model.row_lower, model.row_upper,
                        model.starts, model.indices, model.values, integer_columns=model.z if binary else None)


def vertex_formulation(data, extension=None, *, saa=False):
    """Independent PuLP translation of §3.2 at each kink/box vertex."""
    problem = pulp.LpProblem("vertex_ldr", pulp.LpMinimize)
    n, N = data.n, data.N
    x = [pulp.LpVariable(f"x{i}", lowBound=0) for i in range(n)]
    if extension is None:
        problem += pulp.lpDot(data.purchase, x) == data.budget
        penalty = np.zeros(n)
        expense = -data.revenue
        listing = 0
    else:
        z = [pulp.LpVariable(f"z{i}", cat="Binary") for i in range(n)]
        for i in range(n):
            problem += x[i] <= extension.max_order[i] * z[i]
        if extension.shelf is not None:
            problem += pulp.lpDot(extension.space, x) <= extension.shelf
        penalty = extension.shortage
        expense = data.purchase - data.revenue - penalty
        listing = pulp.lpDot(extension.listing, z)
    weight = data.revenue + penalty
    if saa:
        leftovers = [[pulp.LpVariable(f"y{s}_{i}", lowBound=0) for i in range(n)] for s in range(N)]
        for s, sample in enumerate(data.samples):
            for i in range(n):
                problem += leftovers[s][i] >= x[i] - sample[i]
        problem += (pulp.lpDot(expense, x) + listing
                    + pulp.lpSum(pulp.lpDot(weight, leftovers[s]) + float(penalty @ sample)
                                 for s, sample in enumerate(data.samples)) / N)
        value = solve(problem)
        return value, np.array([v.value() for v in x]), np.array([v.value() for v in z])

    alpha = [pulp.LpVariable(f"alpha{s}") for s in range(N)]
    beta = pulp.LpVariable("beta", lowBound=0)
    for s, sample in enumerate(data.samples):
        t = [pulp.LpVariable(f"t{s}_{i}") for i in range(n)]
        r = [pulp.LpVariable(f"r{s}_{i}", lowBound=0) for i in range(n)]
        q = [[pulp.LpVariable(f"q{s}_{i}_{j}") for j in range(n)] for i in range(n)]
        problem += beta >= pulp.lpDot(weight, r)
        for delta_tuple in product(*zip(-sample, np.zeros(n), data.upper_demand - sample, strict=True)):
            delta = np.asarray(delta_tuple)
            norm = np.abs(delta).sum()
            demand = sample + delta
            y = [t[i] + pulp.lpDot(q[i], delta) + norm * r[i] for i in range(n)]
            for i in range(n):
                problem += y[i] >= 0
                problem += y[i] >= x[i] - demand[i]
            problem += alpha[s] >= pulp.lpDot(weight, y) + float(penalty @ demand) - norm * beta
    problem += pulp.lpDot(expense, x) + listing + data.radius * beta + pulp.lpSum(alpha) / N
    return solve(problem)


def assortment(data, shelf, *, listing=None):
    listing = np.full(data.n, 2.0) if listing is None else np.asarray(listing)
    return Assortment(listing, np.ones(data.n), shelf, data.upper_demand, np.full(data.n, 0.4))


def test_eq10_matches_independent_box_kink_formulation():
    data = generate_news_instance(2, 4, 17, 3.0)
    model = build_master(data)
    result = direct(model)
    expected = vertex_formulation(data)
    assert result.status == "optimal"
    assert result.objective == pytest.approx(expected, rel=1e-8, abs=1e-8)
    assert 0 < len(model.initial_columns) < model.full_columns
    cg = solve_cg(model)
    assert cg.status == "optimal"
    assert cg.objective == pytest.approx(expected, rel=1e-6)
    bd = solve_benders(data)
    assert bd.status == "optimal"
    assert bd.objective == pytest.approx(expected, rel=1e-6)


def test_assortment_mip_matches_independent_box_kink_formulation():
    data = NewsInstance([[3, 5], [6, 5], [4, 2]], [10, 8], [5, 3], [1, 1], 9, 0.5)
    extension = assortment(data, 7)
    model = build_master(data, extension=extension)
    result = direct(model, binary=True)
    expected = vertex_formulation(data, extension)
    assert result.status == "optimal"
    assert result.objective == pytest.approx(expected, rel=1e-8, abs=1e-8)
    for i in range(data.n):
        for binary in (0, 1):
            branch = build_master(data, extension=extension, fixed={i: binary})
            assert np.array_equal(branch.cost, model.cost)
            assert np.array_equal(branch.indices, model.indices)
            assert np.array_equal(branch.values, model.values)
            assert branch.lower[branch.z[i]] == branch.upper[branch.z[i]] == binary


def test_event_costs_agree_with_joint_master_epigraph():
    data = generate_news_instance(2, 4, 39, 3.0)
    model = build_master(data)
    result = direct(model)
    x, beta = result.primal[model.x], result.primal[model.beta]
    subproblem_objectives = []
    for s in range(data.N):
        event = direct(build_event(data, s, x, beta))
        assert event.status == "optimal"
        subproblem_objectives.append(event.objective)
    rebuilt = -data.revenue @ x + data.radius * beta + sum(subproblem_objectives)
    assert rebuilt == pytest.approx(result.objective, rel=1e-8, abs=1e-8)


def test_all_open_loose_shelf_phase_a_limit():
    data = generate_news_instance(3, 5, 41, 2.0)
    zero = np.zeros(data.n)
    max_order = data.budget / data.purchase
    ext = Assortment(zero, np.ones(data.n), float(max_order.sum()), max_order, zero, match_phase_a=True)
    restricted = build_master(data, extension=ext, fixed=dict.fromkeys(range(data.n), 1))
    result = direct(restricted, binary=True)
    assert result.status == "optimal"
    assert result.objective == pytest.approx(direct(build_master(data)).objective, rel=1e-8)


def test_zero_radius_has_the_empirical_saa_assortment():
    data = NewsInstance([[3, 5], [6, 5], [4, 2]], [10, 8], [5, 3], [1, 1], 9, 0)
    extension = assortment(data, 6, listing=(1.1, 4.3))
    model = build_master(data, extension=extension)
    result = direct(model, binary=True)
    expected, _, z = vertex_formulation(data, extension, saa=True)
    assert result.status == "optimal"
    assert result.objective == pytest.approx(expected, rel=1e-8)
    assert result.primal[model.z] == pytest.approx(z)


def test_cost_decreases_with_shelf_and_increases_with_radius():
    data = NewsInstance([[3, 5], [6, 5], [4, 2]], [10, 8], [5, 3], [1, 1], 9, 0.5)
    loose = assortment(data, 7)
    tight = replace(loose, shelf=5)
    result = direct(build_master(data, extension=loose), binary=True)
    less_shelf = direct(build_master(data, extension=tight), binary=True)
    higher_radius = direct(build_master(replace(data, radius=2), extension=loose), binary=True)
    assert all(r.status == "optimal" for r in (result, less_shelf, higher_radius))
    assert result.objective <= less_shelf.objective + 1e-8
    assert result.objective <= higher_radius.objective + 1e-8


def test_branch_price_and_mip_match_enumeration_with_cg():
    data = NewsInstance([[3, 5, 6], [6, 5, 2], [4, 2, 4], [2, 7, 5]],
                        [10, 8, 9], [5, 3, 4], [1, 1, 1], 12, 1.0)
    extension = replace(assortment(data, 10), min_count=1, max_count=2)
    optimums = []
    for z in product((0, 1), repeat=data.n):
        candidate = solve_cg(build_master(data, extension=extension, fixed=dict(enumerate(z))))
        if extension.min_count <= sum(z) <= extension.max_count:
            assert candidate.status == "optimal"
            optimums.append(candidate.objective)
        else:
            assert candidate.status == "infeasible"
    expected = min(optimums)
    mip = direct(build_master(data, extension=extension), binary=True)
    bp = solve_branch_price(data, extension)
    rounded = solve_rounding(data, extension)
    assert mip.status == bp.status == "optimal"
    assert mip.objective == pytest.approx(expected, rel=1e-6)
    assert bp.objective == pytest.approx(expected, rel=1e-6)
    assert bp.best_bound <= bp.objective + 1e-8 and bp.nodes > 1
    assert rounded.status == "heuristic" and rounded.objective >= expected - 1e-8
    assert set(bp.z) <= {0, 1} and extension.min_count <= sum(bp.z) <= extension.max_count
