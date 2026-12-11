"""Compare equal-size scenario reductions against a certified finite-set robust optimum."""

import argparse
import json
from collections import defaultdict, deque
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from itertools import product
from pathlib import Path
from time import perf_counter

import numpy as np
import pulp

from .calibration import _metadata
from .decomposition import RELATIVE_GAP
from .deterministic_equivalent import _solve_scenarios
from .experiment_summary import _range_fields, _ranges, _read, _write
from .experiments import ROBUSTNESS_SIZES, SEEDS, TIME_LIMIT, _Ledger, _awake_during_measurement
from .finite_ccg import evaluate_finite, solve_finite_ccg
from .instance import generate_instance
from .robustness_experiment import SAMPLING_STREAMS, sampled_demands
from .scenario_reduction import KMEDOIDS_MAX_ITERATIONS, kmedoids_subset, random_subset
from .solvers import TimeLimitReached


SCENARIO_COUNTS = (200, 1000, 5000)
SMALL_FRACTION = 0.10
REDUCERS = {"random": random_subset, "kmedoids": kmedoids_subset}
REDUCTION_STREAMS = {"random": 101, "kmedoids": 102}
METHODS = ("full_ccg", *REDUCERS, "ccg_active")
KEYS = ("I", "J", "N", "seed", "method")
FIELDS = KEYS + (
    "status", "reference_status", "k", "fraction_retained", "scenario_indices", "iterations",
    "full_optimum", "reference_lower_bound", "reference_upper_bound", "reduced_optimum",
    "reduced_lower_bound", "full_set_cost", "worst_scenario_index", "regret", "relative_regret",
    "regret_lower_bound", "regret_upper_bound", "positive_regret", "active_value_sufficient",
    "reduction_time", "solve_time", "evaluation_time", "runtime", "active_discovery_time",
    "runtime_with_active_discovery", "master_time", "separation_time", "error",
)
SUMMARY_METRICS = (
    "k", "fraction_retained", "full_set_cost", "regret", "relative_regret", "reduction_time",
    "solve_time", "evaluation_time", "runtime", "active_discovery_time", "runtime_with_active_discovery",
)


def _record_regret(row):
    """Use certified reference bounds and leave point regret blank after a reference timeout."""
    lower, upper = float(row["reference_lower_bound"]), float(row["reference_upper_bound"])
    full_cost = row["full_set_cost"]
    row.update(regret_lower_bound=max(0.0, full_cost - upper), regret_upper_bound=max(0.0, full_cost - lower))
    if row["reference_status"] != "converged":
        return
    optimum = float(row["full_optimum"])
    scale = max(1.0, abs(optimum))
    tolerance = RELATIVE_GAP * scale
    regret = full_cost - optimum
    if regret < -tolerance:
        raise RuntimeError(f"Full-set evaluation beats the certified reference by {-regret:g}")
    regret = max(0.0, regret)
    row.update(regret=regret, relative_regret=regret / scale, positive_regret=int(regret > tolerance))
    if row["method"] == "ccg_active":
        row["active_value_sufficient"] = int(abs(row["reduced_optimum"] - optimum) <= tolerance)


def _run(case, method, baseline=None):
    """Run one independently resumable method and price its design on all N draws."""
    I, J, N, seed = case
    instance = generate_instance(I, J, seed)
    demands = sampled_demands(instance, seed, "uniform", sample_count=N)
    row = dict(zip(KEYS, (*case, method), strict=True))
    start = perf_counter()
    phase = "solve_time"
    phase_start = start
    try:
        if method == "full_ccg":
            answer = solve_finite_ccg(instance, demands, time_limit=TIME_LIMIT)
            k = len(answer.active_indices)
            row.update(status=answer.status, reference_status=answer.status, k=k, fraction_retained=k / N,
                       scenario_indices=json.dumps([int(index) for index in answer.active_indices]),
                       iterations=answer.iterations, reference_lower_bound=answer.lower_bound,
                       reference_upper_bound=answer.upper_bound, full_set_cost=answer.value,
                       worst_scenario_index=answer.scenario_index,
                       reduction_time=0.0, solve_time=answer.total_time, evaluation_time=0.0,
                       master_time=answer.master_time, separation_time=answer.separation_time,
                       active_discovery_time=0.0)
            if answer.status == "converged":
                row["full_optimum"] = answer.value
            _record_regret(row)
        else:
            k = int(baseline["k"])
            row.update(k=k, fraction_retained=k / N, reference_status=baseline["status"],
                       full_optimum=baseline.get("full_optimum"),
                       reference_lower_bound=baseline["reference_lower_bound"],
                       reference_upper_bound=baseline["reference_upper_bound"],
                       active_discovery_time=float(baseline["runtime"]) if method == "ccg_active" else 0.0)
            phase = "reduction_time"
            if method == "ccg_active":
                indices = np.array(json.loads(baseline["scenario_indices"]), dtype=int)
            else:
                rng = np.random.default_rng(np.random.SeedSequence([*case, REDUCTION_STREAMS[method]]))
                indices = REDUCERS[method](demands, k, rng)
            phase_start = perf_counter()
            row.update(scenario_indices=json.dumps(indices.tolist()), reduction_time=phase_start - start)
            phase = "solve_time"
            answer = _solve_scenarios(instance, demands[indices], time_limit=TIME_LIMIT - (phase_start - start))
            row.update(reduced_optimum=answer.value, reduced_lower_bound=answer.lower_bound,
                       solve_time=perf_counter() - phase_start)
            phase = "evaluation_time"
            phase_start = perf_counter()
            worst = evaluate_finite(instance, answer.y, answer.z, demands,
                                    time_limit=TIME_LIMIT - (phase_start - start))
            row.update(status="converged", full_set_cost=worst.value, worst_scenario_index=worst.scenario_index,
                       evaluation_time=perf_counter() - phase_start)
            _record_regret(row)
    except TimeLimitReached as error:
        row.update(status="time_limit", error=str(error))
        row[phase] = perf_counter() - phase_start
    except (pulp.PulpSolverError, RuntimeError) as error:
        row.update(status="error", error=str(error))
        row.setdefault(phase, perf_counter() - phase_start)
    row["runtime"] = perf_counter() - start
    row["runtime_with_active_discovery"] = row["runtime"] + row.get("active_discovery_time", 0.0)
    return row


def _write_metadata(results_dir):
    path = results_dir / "meta.json"
    previous = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    metadata = json.loads(json.dumps(_metadata()))
    experiment = {
        "sizes": ROBUSTNESS_SIZES, "scenario_counts": SCENARIO_COUNTS, "seeds": SEEDS,
        "time_limit_seconds": TIME_LIMIT, "relative_gap_and_regret_tolerance": RELATIVE_GAP,
        "small_set_fraction_threshold": SMALL_FRACTION,
        "uniform_stream": SAMPLING_STREAMS["uniform"], "sample_entropy": ["I", "J", "seed", "uniform_stream"],
        "nested_scenario_counts": True, "reduction_streams": REDUCTION_STREAMS,
        "reduction_entropy": ["I", "J", "N", "seed", "method_stream"],
        "kmedoids_metric": "Euclidean distance on unscaled demand vectors",
        "kmedoids_initialization": "seeded k-medoids++", "kmedoids_max_iterations": KMEDOIDS_MAX_ITERATIONS,
        "ccg_initial_scenario_index": 0,
        "reduced_solve": "Solve one explicit scenario master and evaluate all full-set scenarios with reusable LPs.",
        "runtime": "Includes selection, solve and full-set evaluation. Common sample generation is excluded. Active-set discovery is also recorded and added in a separate total.",
    }
    experiment = json.loads(json.dumps(experiment))
    if "finite_experiment" in previous and (
        previous["finite_experiment"] != experiment
        or any(previous.get(key) != metadata[key] for key in ("solver", "machine", "python", "numpy"))
    ):
        raise ValueError("Finite experiment provenance differs. Choose a new results directory.")
    pending = path.with_suffix(".json.finite.tmp")
    pending.write_text(json.dumps({**metadata, **previous, "finite_experiment": experiment}, indent=2) + "\n",
                       encoding="utf-8")
    pending.replace(path)


def _summary(results_dir):
    raw = _read(results_dir / "finite_runs.csv")
    groups = defaultdict(list)
    for row in raw:
        groups[tuple(int(row[field]) for field in KEYS[:3]) + (row["method"],)].append(row)
    fields = (*KEYS[:3], "method", "expected_seeds", "completed_runs", "converged_runs",
              "regret_comparisons", "positive_regrets", *_range_fields(SUMMARY_METRICS))
    records = []
    for group, rows in sorted(groups.items()):
        record = dict(zip((*KEYS[:3], "method"), group, strict=True))
        record.update(expected_seeds=len(SEEDS), completed_runs=len(rows),
                      converged_runs=sum(r["status"] == "converged" for r in rows),
                      regret_comparisons=sum(bool(r["regret"]) for r in rows),
                      positive_regrets=sum(r["positive_regret"] == "1" for r in rows))
        records.append({**record, **_ranges(rows, SUMMARY_METRICS)})
    _write(results_dir / "summary_finite.csv", fields, records)

    expected = len(ROBUSTNESS_SIZES) * len(SCENARIO_COUNTS) * len(SEEDS)
    priced = [row for row in raw if row["status"] == "converged" and row["regret"]]
    checks = (
        ("small_master", "full_ccg", f"k/N <= {SMALL_FRACTION:g}",
         lambda r: float(r["fraction_retained"]) <= SMALL_FRACTION),
        ("active_set_sufficient", "ccg_active", "Restricted optimum and full-set regret within tolerance",
         lambda r: r["active_value_sufficient"] == "1" and r["positive_regret"] == "0"),
        ("random_positive_regret", "random", "Full-set regret above relative tolerance",
         lambda r: r["positive_regret"] == "1"),
        ("kmedoids_positive_regret", "kmedoids", "Full-set regret above relative tolerance",
         lambda r: r["positive_regret"] == "1"),
    )
    decisions = []
    for test, method, criterion, supports in checks:
        rows = [r for r in priced if r["method"] == method]
        hits = sum(supports(r) for r in rows)
        verdict = "not_confirmed" if hits < len(rows) else "confirmed" if hits == expected else "inconclusive"
        decisions.append(dict(test=test, criterion=criterion, expected=expected, assessed=len(rows),
                              supported=hits, verdict=verdict))
    verdicts = {row["verdict"] for row in decisions}
    overall = "not_confirmed" if "not_confirmed" in verdicts else "inconclusive" if "inconclusive" in verdicts else "confirmed"
    decisions.append(dict(test="combined", criterion="All component checks on every case", expected=expected,
                          assessed="", supported="", verdict=overall))
    _write(results_dir / "finite_hypothesis.csv", ("test", "criterion", "expected", "assessed", "supported", "verdict"),
           decisions)


def run_experiment(results_dir: Path, jobs: int) -> None:
    """Resume the paired grid and durably append each method as it finishes."""
    results_dir.mkdir(parents=True, exist_ok=True)
    _write_metadata(results_dir)
    ledger = _Ledger(results_dir / "finite_runs.csv", FIELDS, KEYS)
    cases = [(I, J, N, seed) for (I, J), N, seed in product(ROBUSTNESS_SIZES, SCENARIO_COUNTS, SEEDS)]
    queue = deque()

    def queue_reductions(case, baseline):
        if not baseline.get("k") or int(baseline["k"]) == 0:
            return
        for method in METHODS[1:]:
            if ledger.get((*case, method)) is None:
                queue.appendleft((case, method, baseline))

    for case in cases:
        if (baseline := ledger.get((*case, "full_ccg"))) is None:
            queue.append((case, "full_ccg", None))
        else:
            queue_reductions(case, baseline)
    if queue:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            pending = {}
            while queue or pending:
                while queue and len(pending) < jobs:
                    case, method, baseline = queue.popleft()
                    pending[pool.submit(_run, case, method, baseline)] = (case, method)
                done, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in done:
                    case, method = pending.pop(future)
                    row = future.result()
                    ledger.append(row)
                    print(f"Finite {case} {method} {row['status']}", flush=True)
                    if method == "full_ccg":
                        queue_reductions(case, row)
    _summary(results_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    with _awake_during_measurement():
        run_experiment(args.results_dir, args.jobs)


if __name__ == "__main__":
    main()
