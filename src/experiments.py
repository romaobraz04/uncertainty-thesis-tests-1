"""Run the seeded E1–E3 experiment grids and resume from completed CSV rows."""

import argparse
import csv
import json
import os
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter

import pulp

from .benders import solve_benders
from .calibration import _metadata, _repair_interrupted_append
from .ccg import solve_ccg
from .deterministic_equivalent import solve_deterministic_equivalent
from .instance import generate_instance
from .solvers import TimeLimitReached


TIME_LIMIT = 600.0
SEEDS = tuple(range(1, 6))
SIZES = ((5, 10), (8, 15), (10, 20), (12, 30))
ROBUSTNESS_SIZES = ((8, 15), (10, 20))
DECOMPOSITIONS = {"benders": solve_benders, "ccg": solve_ccg}
RUN_KEYS = ("algorithm", "I", "J", "gamma", "seed")
RUN_FIELDS = RUN_KEYS + (
    "status", "optimal_value", "incumbent_value", "gap", "iterations", "total_time",
    "master_time", "separation_time", "final_master_rows", "final_master_cols",
    "lower_bound", "upper_bound", "y", "z", "error",
)


@contextmanager
def _awake_during_measurement():
    """Keep Windows out of idle standby while this process measures runtimes."""
    if os.name != "nt":
        yield
        return

    import ctypes

    set_state = ctypes.WinDLL("kernel32", use_last_error=True).SetThreadExecutionState
    set_state.argtypes = [ctypes.c_uint32]
    set_state.restype = ctypes.c_uint32
    continuous, system_required = 0x80000000, 0x00000001
    previous = set_state(continuous | system_required)
    if previous == 0:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        set_state(previous | continuous)


def _budgets(J):
    return 1, (J + 3) // 4, (J + 1) // 2


def _grid(sizes, budgets, algorithms):
    return [(algorithm, I, J, gamma, seed) for I, J in sizes for gamma in budgets(J)
            for seed in SEEDS for algorithm in algorithms]


class _Ledger:
    """Append full run records in the parent and repair a partial final write on resume."""

    def __init__(self, path, fields, keys):
        self.path, self.fields, self.keys = path, fields, keys
        _repair_interrupted_append(path)
        self.rows = {}
        if path.exists() and path.stat().st_size:
            with path.open(newline="", encoding="utf-8") as file:
                reader = csv.DictReader(file)
                if tuple(reader.fieldnames) != fields:
                    raise ValueError(f"Unexpected CSV columns in {path}")
                for row in reader:
                    self.rows[self.key(row)] = row

    def key(self, row):
        return tuple("" if row[key] is None else str(row[key]) for key in self.keys)

    def get(self, values):
        return self.rows.get(tuple("" if value is None else str(value) for value in values))

    def append(self, row):
        key = self.key(row)
        if key in self.rows:
            raise ValueError(f"Duplicate experiment result for {key}")
        header = not self.path.exists() or self.path.stat().st_size == 0
        with self.path.open("a", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, self.fields)
            if header:
                writer.writeheader()
            writer.writerow(row)
            file.flush()
            os.fsync(file.fileno())
        self.rows[key] = row


def _run_design(key):
    """Solve one design and distinguish its feasible value from a certified optimum."""
    algorithm, I, J, gamma, seed = key
    instance = generate_instance(I, J, seed)
    row = dict(zip(RUN_KEYS, key, strict=True))
    start = perf_counter()
    try:
        if algorithm == "deterministic_equivalent":
            answer = solve_deterministic_equivalent(instance, gamma, time_limit=TIME_LIMIT)
            elapsed = perf_counter() - start
            row.update(status="converged", total_time=elapsed, master_time=elapsed,
                       separation_time=0.0, iterations=1, optimal_value=answer.value,
                       gap=max(0.0, answer.value - answer.lower_bound) / max(1.0, abs(answer.value)),
                       lower_bound=answer.lower_bound, upper_bound=answer.value,
                       final_master_rows=answer.master_rows, final_master_cols=answer.master_cols)
        else:
            answer = DECOMPOSITIONS[algorithm](instance, gamma, time_limit=TIME_LIMIT)
            row.update(status=answer.status, total_time=answer.total_time, master_time=answer.master_time,
                       separation_time=answer.separation_time, iterations=answer.iterations, gap=answer.gap,
                       optimal_value=answer.value if answer.status == "converged" else "",
                       lower_bound=answer.lower_bound, upper_bound=answer.upper_bound,
                       final_master_rows=answer.final_master_rows, final_master_cols=answer.final_master_cols)
        row.update(incumbent_value=answer.value, y=json.dumps(answer.y.tolist()), z=json.dumps(answer.z.tolist()))
    except TimeLimitReached as timeout:
        row.update(status="time_limit", total_time=perf_counter() - start, lower_bound=timeout.bound)
    except (pulp.PulpSolverError, RuntimeError) as error:
        row.update(status="error", total_time=perf_counter() - start, error=str(error))
    return row


def _run_evaluation(design, cell):
    from .robustness_experiment import evaluate_cell

    I, J, gamma, seed = (int(design[name]) for name in ("I", "J", "gamma", "seed"))
    instance = generate_instance(I, J, seed)
    start = perf_counter()
    try:
        row = evaluate_cell(instance, gamma, seed, json.loads(design["y"]), json.loads(design["z"]),
                            *cell, time_limit=TIME_LIMIT)
    except (pulp.PulpSolverError, RuntimeError) as error:
        evaluation, gamma_eval = cell
        row = dict(I=I, J=J, gamma_design=gamma, seed=seed, evaluation=evaluation, gamma_eval=gamma_eval,
                   status="error", sample_count=0, evaluation_time=perf_counter() - start, error=str(error))
    return {**row, "design_status": design["status"], "design_gap": design.get("gap", "")}


def _write_metadata(results_dir):
    from .robustness_experiment import SAMPLE_COUNT, SAMPLING_STREAMS, SHORTAGE_TOL

    path = results_dir / "meta.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    proposed = json.loads(json.dumps({**_metadata(), "experiments": {
        "time_limit_seconds": TIME_LIMIT, "seeds": SEEDS, "e1_size": (4, 8), "e1_budgets": (0, 1, 2, 3),
        "e2_sizes": SIZES, "e2_budget_rule": "1, ceil(J/4), ceil(J/2)",
        "e2_largest_size_rule": "Run both algorithms at seed 1 and ceil(J/2); drop the rest of the size if a pilot reaches the time limit.",
        "e3_sizes": ROBUSTNESS_SIZES, "e3_design_budget_rule": "0, 1, ceil(J/4), ceil(J/2)",
        "e3_design_source": "Reuse matching E2 C&CG designs, including identified time-limit incumbents.",
        "e3_sample_count_per_sampler": SAMPLE_COUNT, "e3_shortage_tolerance": SHORTAGE_TOL,
        "e3_sampling_streams": SAMPLING_STREAMS, "e3_rng_entropy": ["I", "J", "seed", "stream"],
        "e3_standard_deviation": "population standard deviation (ddof=0)",
        "e3_percentile_method": "linear", "e4": "omitted (optional)",
    }}))
    if "experiments" in saved and any(saved.get(key) != proposed[key] for key in ("experiments", "solver", "machine", "numpy", "python")):
        raise ValueError("Experiment provenance differs. Use another results directory.")
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps({**proposed, **saved, "experiments": proposed["experiments"]}, indent=2) + "\n",
                         encoding="utf-8")
    temporary.replace(path)


def _largest_size_decision(results_dir, e2, pilot):
    rows = [e2.get(key) for key in pilot]
    if any(row is None for row in rows):
        return None
    if any(row["status"] == "time_limit" for row in rows):
        decision = "dropped_after_time_limit"
    elif all(row["status"] == "converged" for row in rows):
        decision = "include"
    else:
        decision = "pilot_error"
    path = results_dir / "e2_size_decision.csv"
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("I", "J", "pilot_gamma", "pilot_seed", "benders_status", "ccg_status", "decision"))
        writer.writerow((*pilot[0][1:], *(row["status"] for row in rows), decision))
    return decision


def run_experiments(results_dir: Path, jobs: int) -> None:
    """Schedule pending designs and evaluate each completed C&CG design."""
    from .experiment_summary import write_summaries
    from .robustness_experiment import EVALUATION_FIELDS, evaluation_cells

    results_dir.mkdir(parents=True, exist_ok=True)
    _write_metadata(results_dir)
    e1, e2, e3 = (_Ledger(results_dir / f"e{n}_runs.csv", RUN_FIELDS, RUN_KEYS) for n in (1, 2, 3))
    evals = _Ledger(results_dir / "e3_evaluations.csv", EVALUATION_FIELDS + ("design_status", "design_gap", "error"),
                    ("I", "J", "gamma_design", "seed", "evaluation", "gamma_eval"))
    I, J = SIZES[-1]
    pilot = [(algorithm, I, J, _budgets(J)[-1], SEEDS[0]) for algorithm in DECOMPOSITIONS]
    large_grid = _grid(SIZES[-1:], _budgets, DECOMPOSITIONS)
    design_queue, eval_queue = deque(), deque()
    pilot_decision = _largest_size_decision(results_dir, e2, pilot)

    def queue_designs(ledger, keys):
        design_queue.extend((ledger, key) for key in keys if ledger.get(key) is None)

    def queue_evaluations(design):
        I, J, gamma, seed = (int(design[name]) for name in ("I", "J", "gamma", "seed"))
        if (I, J) not in ROBUSTNESS_SIZES or design["algorithm"] != "ccg" or not design.get("y"):
            return
        for cell in evaluation_cells(J):
            if evals.get((I, J, gamma, seed, *cell)) is None:
                (eval_queue.append if cell[0] == "worst_case" else eval_queue.appendleft)((design, cell))

    queue_designs(e2, pilot)
    queue_designs(e1, _grid(((4, 8),), lambda _: (0, 1, 2, 3), (*DECOMPOSITIONS, "deterministic_equivalent")))
    queue_designs(e3, _grid(ROBUSTNESS_SIZES, lambda _: (0,), ("ccg",)))
    queue_designs(e2, _grid(SIZES[:-1], _budgets, DECOMPOSITIONS))
    if pilot_decision == "include":
        queue_designs(e2, large_grid)
    for row in [*e2.rows.values(), *e3.rows.values()]:
        queue_evaluations(row)

    def record_design(ledger, row):
        ledger.append(row)
        if ledger in (e2, e3):
            queue_evaluations(row)
        print(f"{ledger.path.stem} {ledger.key(row)} {row['status']}", flush=True)

    with ProcessPoolExecutor(max_workers=jobs) as pool:
        pending = {}
        last_summary = perf_counter()
        while pending or design_queue or eval_queue:
            active_evaluations = sum(ledger is evals for ledger in pending.values())
            while len(pending) < jobs and (design_queue or eval_queue):
                if eval_queue and (not design_queue or active_evaluations < max(1, jobs // 2)):
                    pending[pool.submit(_run_evaluation, *eval_queue.popleft())] = evals
                    active_evaluations += 1
                else:
                    ledger, key = design_queue.popleft()
                    pending[pool.submit(_run_design, key)] = ledger
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                ledger = pending.pop(future)
                row = future.result()
                if ledger is evals:
                    ledger.append(row)
                    print(f"{ledger.path.stem} {ledger.key(row)} {row['status']}", flush=True)
                else:
                    record_design(ledger, row)
            if pilot_decision is None:
                pilot_decision = _largest_size_decision(results_dir, e2, pilot)
                if pilot_decision == "include":
                    queue_designs(e2, large_grid)
                if pilot_decision is not None:
                    print(f"E2 largest size decision {pilot_decision}", flush=True)
            if perf_counter() - last_summary >= 20:
                write_summaries(results_dir)
                last_summary = perf_counter()
    write_summaries(results_dir)


def main() -> None:
    """Run all required experiments, or regenerate tables from finished rows."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--summary-only", action="store_true")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    if args.summary_only:
        from .experiment_summary import write_summaries
        write_summaries(args.results_dir)
    else:
        with _awake_during_measurement():
            run_experiments(args.results_dir, args.jobs)


if __name__ == "__main__":
    main()
