"""Validate the recourse LPs, the separation MIP, and the extensive form."""

from itertools import combinations

import numpy as np
import pulp

from src.deterministic_equivalent import solve_deterministic_equivalent, solve_nominal
from src.instance import Instance, generate_instance
from src.recourse import solve_dual, solve_primal
from src.separation import separate
from src.solvers import solve


ABS_TOL = 1e-7
REL_TOL = 1e-9


def assert_close(actual, expected, message=""):
    np.testing.assert_allclose(actual, expected, atol=ABS_TOL, rtol=REL_TOL, err_msg=message)


def scenario_costs(instance, z, gamma):
    """Solve the primal recourse LP for each feasible set of deviations."""
    costs = {}
    for size in range(gamma + 1):
        for customers in combinations(range(instance.J), size):
            g = np.zeros(instance.J, dtype=int)
            g[list(customers)] = 1
            costs[tuple(g)] = solve_primal(instance, z, instance.demand(g)).value
    return costs


def assert_dual_witness(instance, z, d, result):
    """Check feasibility and recover the reported value from the dual variables."""
    assert np.all(result.pi >= -ABS_TOL)
    assert np.all(result.pi <= instance.p + ABS_TOL)
    assert np.all(result.mu >= -ABS_TOL)
    assert np.all(result.pi[None, :] - result.mu[:, None] <= instance.c + ABS_TOL)
    assert_close(d @ result.pi - z @ result.mu, result.value)


def test_recourse_strong_duality_on_100_random_inputs():
    instance = generate_instance(4, 7, seed=41)
    rng = np.random.default_rng(42)

    for trial in range(100):
        z = instance.K * rng.uniform() * rng.uniform(size=instance.I)
        d = instance.dbar * rng.uniform(0, 2, size=instance.J)
        primal = solve_primal(instance, z, d)
        dual = solve_dual(instance, z, d)

        assert_close(primal.value, dual.value, f"random input {trial}")
        assert np.all(primal.x >= -ABS_TOL)
        assert np.all(primal.u >= -ABS_TOL)
        assert np.all(primal.x.sum(axis=1) <= z + ABS_TOL)
        assert np.all(primal.x.sum(axis=0) + primal.u >= d - ABS_TOL)
        assert_close((instance.c * primal.x).sum() + instance.p @ primal.u, primal.value)
        assert_dual_witness(instance, z, d, dual)


def test_separation_matches_brute_force():
    for seed, gamma, capacity_fraction in [(21, 0, 0.35), (22, 1, 0), (23, 3, 0.4), (24, 8, 1)]:
        instance = generate_instance(3, 8, seed=seed)
        z = capacity_fraction * instance.K
        worst = separate(instance, z, gamma)
        costs = scenario_costs(instance, z, gamma)

        assert np.all((worst.g == 0) | (worst.g == 1))
        assert worst.g.sum() <= gamma
        assert_close(worst.value, max(costs.values()), f"seed {seed}, budget {gamma}")
        assert_close(worst.upper_bound, max(costs.values()))
        assert_close(worst.value, costs[tuple(worst.g)])
        assert_dual_witness(instance, z, instance.demand(worst.g), worst)


def independent_nominal_value(instance):
    """Solve a single-stage model with the nominal demand written directly in it."""
    model = pulp.LpProblem("independent_nominal", pulp.LpMinimize)
    facilities, customers = range(instance.I), range(instance.J)
    y = {i: pulp.LpVariable(f"y_{i}", cat=pulp.LpBinary) for i in facilities}
    z = {i: pulp.LpVariable(f"z_{i}", lowBound=0) for i in facilities}
    x = {
        (i, j): pulp.LpVariable(f"x_{i}_{j}", lowBound=0)
        for i in facilities
        for j in customers
    }
    u = {j: pulp.LpVariable(f"u_{j}", lowBound=0) for j in customers}
    model += (
        pulp.lpSum(instance.f[i] * y[i] + instance.a[i] * z[i] for i in facilities)
        + pulp.lpSum(instance.c[i, j] * x[i, j] for i in facilities for j in customers)
        + pulp.lpSum(instance.p[j] * u[j] for j in customers)
    )
    for i in facilities:
        model += z[i] <= instance.K[i] * y[i]
        model += pulp.lpSum(x[i, j] for j in customers) <= z[i]
    for j in customers:
        model += pulp.lpSum(x[i, j] for i in facilities) + u[j] >= instance.dbar[j]
    return solve(model)


def test_gamma_zero_equals_nominal():
    instance = generate_instance(4, 5, seed=31)
    expected = independent_nominal_value(instance)
    nominal = solve_nominal(instance)
    robust = solve_deterministic_equivalent(instance, gamma=0)

    assert_close(nominal.value, expected)
    assert_close(robust.value, expected)
    recourse = solve_primal(instance, robust.z, instance.dbar)
    assert_close(robust.recourse_value, recourse.value)
    assert_close(robust.value, instance.f @ robust.y + instance.a @ robust.z + recourse.value)


def test_deterministic_equivalent_is_nondecreasing_in_gamma():
    instance = generate_instance(3, 5, seed=51)
    values = []

    for gamma in range(instance.J + 1):
        result = solve_deterministic_equivalent(instance, gamma)
        worst_cost = max(scenario_costs(instance, result.z, gamma).values())
        assert np.all((result.y == 0) | (result.y == 1))
        assert np.all(result.z >= -ABS_TOL)
        assert np.all(result.z <= instance.K * result.y + ABS_TOL)
        assert_close(result.recourse_value, worst_cost, f"budget {gamma}")
        assert_close(result.value, instance.f @ result.y + instance.a @ result.z + worst_cost)
        assert_close(result.lower_bound, result.value)
        values.append(result.value)

    assert np.all(np.diff(values) >= -ABS_TOL), values


def test_deterministic_equivalent_handles_an_unused_binary_variable():
    """An all-zero facility can disappear from the MIP without affecting feasibility."""
    instance = Instance(f=[0], a=[0], K=[0], c=[[0]], dbar=[1], dhat=[2], p=[0])
    result = solve_deterministic_equivalent(instance, gamma=1)

    assert result.y[0] in (0, 1)
    assert_close(result.z, [0])
    assert_close(result.value, 0)
