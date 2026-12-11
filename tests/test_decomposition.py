"""Check both decomposition algorithms against the small-instance oracle."""

import numpy as np
import pytest

from src import decomposition
from src.benders import solve_benders
from src.ccg import solve_ccg
from src.deterministic_equivalent import solve_deterministic_equivalent
from src.instance import Instance, generate_instance
from src.separation import separate
from src.solvers import TimeLimitReached


MATCH_TOLERANCE = 1e-6
FEASIBILITY_TOLERANCE = 1e-7


@pytest.mark.parametrize(("seed", "gamma"), [(seed, seed % 3 + 1) for seed in range(20)])
def test_decompositions_match_enumeration(seed, gamma):
    instance = generate_instance(4, 8, seed)
    expected = solve_deterministic_equivalent(instance, gamma).value

    for solve in (solve_benders, solve_ccg):
        result = solve(instance, gamma)
        assert result.status == "converged", solve.__name__
        assert result.gap <= MATCH_TOLERANCE
        assert result.value == pytest.approx(expected, rel=MATCH_TOLERANCE)
        assert result.y.shape == result.z.shape == (instance.I,)
        assert np.all(np.isin(result.y, [0, 1]))
        assert np.all(result.z >= 0)
        assert np.all(result.z <= instance.K * result.y + FEASIBILITY_TOLERANCE)

        worst = separate(instance, result.z, gamma).value
        design_value = instance.f @ result.y + instance.a @ result.z + worst
        assert result.value == pytest.approx(design_value, rel=MATCH_TOLERANCE)
        assert result.iterations == len(result.history) > 0
        assert result.total_time >= result.master_time + result.separation_time
        assert result.master_time == pytest.approx(sum(row.master_time for row in result.history))
        assert result.separation_time == pytest.approx(sum(row.separation_time for row in result.history))

        for row in result.history:
            assert row.lb <= expected + MATCH_TOLERANCE * abs(expected)
            assert row.ub >= expected - MATCH_TOLERANCE * abs(expected)
            assert row.master_time >= 0 and row.separation_time >= 0
            assert row.master_rows >= instance.I and row.master_cols >= 2 * instance.I + 1
        for previous, current in zip(result.history, result.history[1:]):
            assert previous.lb <= current.lb
            assert previous.ub >= current.ub
            assert previous.master_rows <= current.master_rows
            assert previous.master_cols <= current.master_cols

        if solve is solve_benders:
            assert result.num_cuts > 0
        else:
            assert result.num_scenarios >= 1


def test_benders_repeated_scenario_can_need_another_cut():
    """The worst demand repeats before its recourse is represented at the current design."""
    instance = Instance(f=[1], a=[1], K=[100], c=[[2]], dbar=[5], dhat=[5], p=[10])
    result = solve_benders(instance, gamma=1)

    assert result.status == "converged"
    assert result.value == pytest.approx(31)
    assert result.z == pytest.approx([10])
    assert result.num_cuts >= 2
    assert result.iterations >= 3


@pytest.mark.parametrize("solve", [solve_benders, solve_ccg])
def test_zero_time_limit_returns_a_certified_incumbent(solve):
    instance = generate_instance(4, 8, seed=2)
    result = solve(instance, gamma=2, time_limit=0)
    worst_penalty = instance.p @ instance.dbar + np.sort(instance.p * instance.dhat)[-2:].sum()

    assert result.status == "time_limit"
    assert result.iterations == len(result.history) == 0
    assert result.y == pytest.approx(np.zeros(instance.I))
    assert result.z == pytest.approx(np.zeros(instance.I))
    assert result.value == pytest.approx(worst_penalty)
    assert result.upper_bound == pytest.approx(worst_penalty)
    assert result.lower_bound == 0
    assert result.gap == pytest.approx(1)


def test_timed_out_master_updates_only_with_reported_lower_bound(monkeypatch):
    instance = Instance(f=[1], a=[1], K=[100], c=[[2]], dbar=[5], dhat=[5], p=[10])
    real_solve = decomposition.solve
    solve_count = 0

    def interrupt_second_master(problem, *, time_limit=None):
        nonlocal solve_count
        solve_count += 1
        if solve_count == 1:
            return real_solve(problem, time_limit=time_limit)
        # A feasible incumbent of this restricted master costs more than its bound.
        incumbent = {"y_0": 1, "z_0": 20, "eta": 500}
        for variable in problem.variables():
            variable.varValue = incumbent[variable.name]
        raise TimeLimitReached(problem.name, bound=10.0)

    monkeypatch.setattr(decomposition, "solve", interrupt_second_master)
    result = solve_benders(instance, gamma=1, time_limit=60)

    assert solve_count == 2
    assert result.status == "time_limit"
    assert result.lower_bound == 10
    assert result.upper_bound == pytest.approx(100)
    assert result.value == pytest.approx(100)
    assert result.gap == pytest.approx(0.9)
