"""Check finite-scenario optimization and reduction on small cases."""

import numpy as np
import pytest

from src.deterministic_equivalent import _solve_scenarios
from src.finite_ccg import evaluate_finite, solve_finite_ccg
from src.instance import Instance, generate_instance
from src.recourse import solve_primal
from src.scenario_reduction import kmedoids_subset, random_subset


def test_finite_ccg_matches_explicit_master():
    instance = generate_instance(3, 5, seed=707)
    rng = np.random.default_rng(815)
    demands = instance.dbar + instance.dhat * rng.random((12, instance.J))
    explicit = _solve_scenarios(instance, demands)
    ccg = solve_finite_ccg(instance, demands)

    assert ccg.status == "converged"
    assert ccg.lower_bound <= explicit.value + 1e-7
    assert ccg.upper_bound >= explicit.value - 1e-7
    assert ccg.gap <= 1e-6
    assert ccg.value == pytest.approx(explicit.value, rel=1e-6)
    assert np.all(ccg.z >= 0)
    assert np.all(ccg.z <= instance.K * ccg.y + 1e-7)
    evaluation = evaluate_finite(instance, ccg.y, ccg.z, demands)
    assert evaluation.value == pytest.approx(ccg.value, rel=1e-9)


def test_finite_evaluation_matches_independent_primal_lps():
    instance = generate_instance(3, 5, seed=336)
    rng = np.random.default_rng(657)
    demands = instance.dbar + instance.dhat * rng.random((9, instance.J))
    y = np.array([1, 0, 1])
    z = 0.65 * instance.K * y
    costs = [solve_primal(instance, z, demand).value for demand in demands]

    evaluation = evaluate_finite(instance, y, z, demands)

    assert evaluation.scenario_index == np.argmax(costs)
    assert evaluation.value == pytest.approx(instance.f @ y + instance.a @ z + max(costs), rel=1e-9)


def test_active_set_can_reconstruct_the_unique_full_solution():
    instance = Instance(f=[1], a=[1], K=[100], c=[[1, 2]], dbar=[1, 1], dhat=[1, 1], p=[10, 10])
    demands = np.array([[0, 6], [6, 0], [4, 4], [4, 4], [0, 0]], dtype=float)
    ccg = solve_finite_ccg(instance, demands)

    indices = ccg.active_indices
    assert ccg.status == "converged"
    assert 1 < len(indices) < len(demands)
    assert len(set(indices)) == len(indices)
    assert all(0 <= index < len(demands) for index in indices)

    reduced = _solve_scenarios(instance, demands[list(indices)])
    evaluated = evaluate_finite(instance, reduced.y, reduced.z, demands)
    assert reduced.z == pytest.approx([8])
    assert reduced.value == pytest.approx(21)
    assert evaluated.value == pytest.approx(ccg.value)


def test_finite_ccg_zero_limit_returns_the_closed_design():
    instance = generate_instance(2, 4, seed=117)
    demands = np.array([instance.dbar, instance.dbar + 0.5 * instance.dhat])
    result = solve_finite_ccg(instance, demands, time_limit=0)

    assert result.status == "time_limit"
    assert result.y == pytest.approx(np.zeros(instance.I))
    assert result.z == pytest.approx(np.zeros(instance.I))
    assert result.lower_bound == 0
    assert result.value == result.upper_bound == pytest.approx(max(demands @ instance.p))


def test_single_medoid_minimizes_l2_distance_sum():
    demands = np.array([[0], [1], [2], [3], [100]], dtype=float)
    distances = np.linalg.norm(demands[:, None, :] - demands[None, :, :], axis=2)
    indices = kmedoids_subset(demands, 1, np.random.default_rng(413))

    np.testing.assert_array_equal(indices, [distances.sum(axis=1).argmin()])


@pytest.mark.parametrize("reducer", [random_subset, kmedoids_subset])
def test_reducers_return_reproducible_distinct_sample_indices(reducer):
    demands = np.repeat(np.array([[4.0, 2.0], [1.0, 3.0]]), 3, axis=0)
    k = 4
    first = reducer(demands, k, np.random.default_rng(695))
    second = reducer(demands, k, np.random.default_rng(695))

    assert len(first) == len(set(first)) == k
    assert all(0 <= index < len(demands) for index in first)
    np.testing.assert_array_equal(first, second)
    assert set(reducer(demands, len(demands), np.random.default_rng(695))) == set(range(len(demands)))
