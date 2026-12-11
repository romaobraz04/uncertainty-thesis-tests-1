"""Solve PuLP models with the project's HiGHS settings."""

from importlib.metadata import version
from math import isfinite, isnan
from time import perf_counter
from dataclasses import dataclass

import highspy
import numpy as np
import pulp

from .news_audit import THREADS, profile_call

TOLERANCES = {
    "mip_rel_gap": 1e-9,
    "mip_abs_gap": 0.0,
    "mip_feasibility_tolerance": 1e-9,
    "primal_feasibility_tolerance": 1e-9,
    "dual_feasibility_tolerance": 1e-9,
}
SOLVER_OPTIONS = {"threads": 1, "random_seed": 0}


class TimeLimitReached(TimeoutError):
    """A solve exceeded its time budget, with a directional bound if available."""

    def __init__(self, problem_name: str, bound: float | None = None):
        super().__init__(f"{problem_name}: HiGHS time limit reached")
        self.bound = bound


class _DeadlineHiGHS(pulp.HiGHS):
    """Account for the time PuLP spends translating its model to HiGHS."""

    def __init__(self, deadline: float):
        super().__init__(msg=False, **TOLERANCES, **SOLVER_OPTIONS)
        self.deadline = deadline

    def callSolver(self, lp):
        lp.solverModel.setOptionValue("time_limit", max(0.0, self.deadline - perf_counter()))
        super().callSolver(lp)


def solve(problem: pulp.LpProblem, *, time_limit: float | None = None) -> float:
    """Return the optimal objective or raise when the allowed seconds expire."""
    if time_limit is not None and isnan(time_limit):
        raise ValueError("time_limit must be a number of seconds")
    if time_limit is not None and time_limit <= 0:
        raise TimeLimitReached(problem.name)
    if time_limit is None or not isfinite(time_limit):
        solver = pulp.HiGHS(msg=False, **TOLERANCES, **SOLVER_OPTIONS)
    else:
        solver = _DeadlineHiGHS(perf_counter() + time_limit)
    problem.solve(solver)
    native = problem.solverModel
    status = native.getModelStatus()

    # PuLP can label an incumbent from an interrupted run as optimal.
    if status == highspy.HighsModelStatus.kTimeLimit:
        bound = _mip_bound(problem) if problem.isMIP() else None
        raise TimeLimitReached(problem.name, bound)
    if status != highspy.HighsModelStatus.kOptimal:
        raise pulp.PulpSolverError(f"{problem.name}: HiGHS returned {status.name}")

    if problem.isMIP():
        gap = native.getInfo().mip_gap
        if not isfinite(gap) or gap > TOLERANCES["mip_rel_gap"]:
            raise pulp.PulpSolverError(f"{problem.name}: HiGHS reported MIP gap {gap}")

    objective = 0.0 if problem.objective is None else pulp.value(problem.objective)
    if objective is None or not isfinite(objective):
        raise pulp.PulpSolverError(f"{problem.name}: no finite objective value")
    return float(objective)


def objective_bound(problem: pulp.LpProblem, objective: float) -> float:
    """Return the solver's directional objective bound after a successful solve."""
    if not problem.isMIP():
        return objective
    bound = _mip_bound(problem)
    if bound is None:
        raise pulp.PulpSolverError(f"{problem.name}: no finite MIP objective bound")
    return bound


class ReusableRhsLP:
    """Solve related PuLP LPs by changing selected constraint right-hand sides."""

    def __init__(self, problem: pulp.LpProblem, row_names):
        if problem.isMIP() or problem.objective is None:
            raise ValueError("a continuous PuLP model with an objective is required")
        solver = pulp.HiGHS(msg=False, **TOLERANCES, **SOLVER_OPTIONS)
        solver.createAndConfigureSolver(problem)
        solver.buildSolverModel(problem)
        self.problem = problem
        self.native = problem.solverModel
        rows = [problem.constraints[name] for name in row_names]
        self.indices = np.array([row.index for row in rows], dtype=np.int32)
        self.senses = np.array([row.sense for row in rows])

    def solve(self, rhs, variables=()) -> tuple[float, np.ndarray]:
        """Return the optimal objective and the requested variables for one RHS."""
        rhs = np.asarray(rhs, dtype=float)
        if rhs.shape != self.indices.shape or not np.isfinite(rhs).all():
            raise ValueError("expected a finite RHS value for each selected constraint")
        lower = np.where(self.senses == pulp.LpConstraintLE, -highspy.kHighsInf, rhs)
        upper = np.where(self.senses == pulp.LpConstraintGE, highspy.kHighsInf, rhs)
        status = self.native.changeRowsBounds(len(rhs), self.indices, lower, upper)
        if status != highspy.HighsStatus.kOk:
            raise pulp.PulpSolverError(f"{self.problem.name}: HiGHS failed to update LP bounds")
        self.native.run()
        status = self.native.getModelStatus()
        if status != highspy.HighsModelStatus.kOptimal:
            raise pulp.PulpSolverError(f"{self.problem.name}: HiGHS returned {status.name}")
        objective = self.problem.sense * self.native.getObjectiveValue()
        objective += self.problem.objective.constant
        values = self.native.getSolution().col_value
        return float(objective), np.array([values[var.index] for var in variables], dtype=float)


def _mip_bound(problem: pulp.LpProblem) -> float | None:
    """Read an available HiGHS MIP bound in the PuLP objective's direction."""
    info = problem.solverModel.getInfo()
    if not info.valid:
        return None
    # PuLP sends maximization objectives to HiGHS with negated coefficients.
    constant = 0.0 if problem.objective is None else problem.objective.constant
    bound = problem.sense * info.mip_dual_bound + constant
    return float(bound) if isfinite(bound) else None


def solver_metadata() -> dict:
    """Return the solver versions, tolerances and reproducibility settings."""
    return {
        "name": "HiGHS via PuLP",
        "version": highspy.Highs().version(),
        "highspy_version": version("highspy"),
        "pulp_version": version("pulp"),
        "tolerances": TOLERANCES.copy(),
        "options": SOLVER_OPTIONS.copy(),
    }


@dataclass(frozen=True)
class SparseResult:
    """Directional bound, primal solution and LP row duals from HiGHS."""

    status: str
    objective: float | None = None
    best_bound: float | None = None
    primal: np.ndarray | None = None
    row_duals: np.ndarray | None = None
    iterations: int = 0
    nodes: int = 0


def solve_sparse(cost, lower, upper, row_lower, row_upper, starts, indices, values, *,
                 time_limit=None, integer_columns=None, method=None, role="master") -> SparseResult:
    """Solve a sparse columnwise minimization model through the native HiGHS API."""
    begin = perf_counter()
    if time_limit is not None and time_limit <= 0:
        return SparseResult("time_limit")
    integer_columns = np.asarray(() if integer_columns is None else integer_columns, dtype=np.int32)
    mip = bool(integer_columns.size)
    with profile_call(role) as timing:
        build_start = perf_counter()
        native = highspy.Highs()
        native.setOptionValue("output_flag", False)
        for key, value in {**TOLERANCES, **SOLVER_OPTIONS, "threads": THREADS}.items():
            native.setOptionValue(key, value)
        if method is not None and not mip:
            if method in {"simplex", "primal", "dual"}:
                native.setOptionValue("solver", "simplex")
                if method != "simplex":
                    native.setOptionValue("simplex_strategy", 4 if method == "primal" else 1)
            else:
                native.setOptionValue("solver", method)
        lp = highspy.HighsLp()
        lp.num_col_, lp.num_row_ = len(cost), len(row_lower)
        lp.col_cost_, lp.col_lower_, lp.col_upper_ = cost, lower, upper
        lp.row_lower_, lp.row_upper_ = row_lower, row_upper
        lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
        lp.a_matrix_.start_, lp.a_matrix_.index_, lp.a_matrix_.value_ = starts, indices, values
        if native.passModel(lp) == highspy.HighsStatus.kError:
            raise pulp.PulpSolverError(f"HiGHS rejected {role} matrix")
        if mip:
            flag = highspy.HighsVarType.kInteger.value
            native.changeColsIntegrality(len(integer_columns), integer_columns,
                                         np.full(len(integer_columns), flag, dtype=np.uint8))
        if time_limit is not None:
            remaining = time_limit - (perf_counter() - begin)
            if remaining <= 0:
                timing.build_time = perf_counter() - build_start
                return SparseResult("time_limit")
            native.setOptionValue("time_limit", remaining)
        timing.build_time = perf_counter() - build_start
        solver_start = perf_counter()
        native.run()
        timing.solver_time = perf_counter() - solver_start
        status = native.getModelStatus()
        if status == highspy.HighsModelStatus.kModelEmpty:
            return SparseResult("optimal", 0.0, 0.0, np.zeros(len(cost)), np.zeros(len(row_lower)))
        labels = {highspy.HighsModelStatus.kOptimal: "optimal",
                  highspy.HighsModelStatus.kInfeasible: "infeasible",
                  highspy.HighsModelStatus.kUnbounded: "unbounded",
                  highspy.HighsModelStatus.kUnboundedOrInfeasible: "unbounded_or_infeasible",
                  highspy.HighsModelStatus.kTimeLimit: "time_limit"}
        if status not in labels:
            raise pulp.PulpSolverError(f"{role}: HiGHS returned {status.name}")
        info, solution = native.getInfo(), native.getSolution()
        primal_feasible = solution.value_valid and info.primal_solution_status == highspy.kSolutionStatusFeasible
        objective = float(native.getObjectiveValue()) if primal_feasible else None
        if objective is not None and not isfinite(objective):
            objective = None
        if mip and info.valid and isfinite(info.mip_dual_bound):
            bound = float(info.mip_dual_bound)
        else:
            bound = objective if labels[status] == "optimal" else None
        return SparseResult(labels[status], objective, bound,
                            np.array(solution.col_value) if primal_feasible else None,
                            np.array(solution.row_dual) if solution.dual_valid and not mip else None,
                            max(0, info.simplex_iteration_count) + max(0, info.ipm_iteration_count),
                            max(0, info.mip_node_count) if mip else 0)
