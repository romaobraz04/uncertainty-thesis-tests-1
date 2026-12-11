"""Repeat interrupted timing measurements and resolve unfinished fixed-design evaluations."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from .experiment_summary import _read, write_summaries
from .experiments import (
    ROBUSTNESS_SIZES, RUN_FIELDS, RUN_KEYS, TIME_LIMIT, _Ledger,
    _awake_during_measurement, _run_design, _run_evaluation,
)


TIMING_GRACE_SECONDS = 1.0
EVAL_KEYS = ("I", "J", "gamma_design", "seed", "evaluation", "gamma_eval")


def _repeat_timing(results_dir: Path, jobs: int) -> None:
    """Repeat anomalous timeouts once, using the original 600-second limit."""
    original = _Ledger(results_dir / "e2_runs.csv", RUN_FIELDS, RUN_KEYS)
    retries = _Ledger(results_dir / "e2_timing_retries.csv", RUN_FIELDS, RUN_KEYS)
    pending = [
        (row["algorithm"], *(int(row[name]) for name in RUN_KEYS[1:]))
        for key, row in original.rows.items()
        if row["status"] == "time_limit" and float(row["total_time"]) > TIME_LIMIT + TIMING_GRACE_SECONDS
        and retries.get(key) is None
    ]
    if not pending:
        return
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(_run_design, key) for key in pending]
        for future in as_completed(futures):
            row = future.result()
            retries.append(row)
            print(f"E2 timing retry {retries.key(row)} {row['status']}", flush=True)


def _enumerate_worst_case(results_dir: Path) -> None:
    """Resolve timed-out worst-case cells without changing the saved C&CG designs."""
    from .instance import generate_instance
    from .robustness_experiment import EVALUATION_FIELDS, enumerate_worst_case

    fields = EVALUATION_FIELDS + ("design_status", "design_gap", "error")
    original = _Ledger(results_dir / "e3_evaluations.csv", fields, EVAL_KEYS)
    recoveries = _Ledger(results_dir / "e3_worst_case_recovery.csv", fields + ("method", "enumerated_scenarios"),
                         EVAL_KEYS)
    designs = [_Ledger(results_dir / f"e{n}_runs.csv", RUN_FIELDS, RUN_KEYS) for n in (2, 3)]
    for key, row in original.rows.items():
        if row["evaluation"] != "worst_case" or row["status"] != "time_limit" or recoveries.get(key) is not None:
            continue
        I, J, gamma, seed, gamma_eval = (int(row[name]) for name in ("I", "J", "gamma_design", "seed", "gamma_eval"))
        design_key = ("ccg", I, J, gamma, seed)
        design = next(ledger.get(design_key) for ledger in designs if ledger.get(design_key) is not None)
        answer = enumerate_worst_case(generate_instance(I, J, seed), gamma, seed,
                                      json.loads(design["y"]), json.loads(design["z"]), gamma_eval,
                                      time_limit=TIME_LIMIT)
        recoveries.append({**answer, "design_status": design["status"], "design_gap": design["gap"]})
        print(f"E3 worst-case recovery {key} {answer['status']}", flush=True)


def _evaluate_design_retries(results_dir: Path) -> None:
    """Evaluate newly certified C&CG designs without changing the original ledger."""
    from .instance import generate_instance
    from .robustness_experiment import EVALUATION_FIELDS, enumerate_worst_case, evaluation_cells

    original = _Ledger(results_dir / "e2_runs.csv", RUN_FIELDS, RUN_KEYS)
    retries = _read(results_dir / "e2_timing_retries.csv")
    fields = EVALUATION_FIELDS + ("design_status", "design_gap", "error", "method", "enumerated_scenarios")
    evaluations = _Ledger(results_dir / "e3_design_retries.csv", fields, EVAL_KEYS)
    for design in retries:
        previous = original.get(original.key(design))
        if (design["algorithm"] != "ccg" or design["status"] != "converged" or previous is None
                or previous["status"] == "converged"):
            continue
        I, J, gamma, seed = (int(design[name]) for name in ("I", "J", "gamma", "seed"))
        if (I, J) not in ROBUSTNESS_SIZES:
            continue
        for cell in evaluation_cells(J):
            evaluation_key = (I, J, gamma, seed, *cell)
            if evaluations.get(evaluation_key) is not None:
                continue
            evaluation, gamma_eval = cell
            if evaluation == "worst_case" and gamma_eval == (J + 1) // 2:
                row = enumerate_worst_case(
                    generate_instance(I, J, seed), gamma, seed, json.loads(design["y"]),
                    json.loads(design["z"]), gamma_eval, time_limit=TIME_LIMIT,
                )
                row.update(design_status=design["status"], design_gap=design["gap"])
            else:
                row = _run_evaluation(design, cell)
                row.update(method="separation_mip" if evaluation == "worst_case" else "primal_lp",
                           enumerated_scenarios=0)
            evaluations.append(row)
            print(f"E3 certified design retry {evaluation_key} {row['status']}", flush=True)


def _record_recovery_metadata(results_dir: Path) -> None:
    """Explain the supplemental ledgers and which measurements feed the summaries."""
    path = results_dir / "meta.json"
    provenance = json.loads(path.read_text(encoding="utf-8"))
    provenance["experiment_recovery"] = {
        "time_limit_seconds": TIME_LIMIT,
        "timing_grace_seconds": TIMING_GRACE_SECONDS,
        "e2_original_runs": "e2_runs.csv",
        "e2_timing_retries": "e2_timing_retries.csv",
        "e2_retry_rule": "Repeat time-limit rows whose recorded elapsed time exceeds the configured limit plus the grace. Keep the original rows and prefer retries in the summary.",
        "e2_retry_idle_standby": "Inhibited on Windows for the recovery process.",
        "e3_original_evaluations": "e3_evaluations.csv",
        "e3_recovery_evaluations": "e3_worst_case_recovery.csv",
        "e3_recovery_rule": "Enumerate full-budget binary scenarios on the unchanged original fixed design, pricing each by recourse LP.",
        "e3_certified_design_evaluations": "e3_design_retries.csv",
        "e3_design_source": "Use original C&CG designs unless an E2 timing retry certifies a design and all its E3 evaluations finish. Reuse the same draws for each instance.",
    }
    temporary = path.with_suffix(".json.recovery.tmp")
    temporary.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    parser.add_argument("--jobs", type=int, default=5)
    parser.add_argument("--stage", choices=("all", "timing", "worst-case", "design-retries"), default="all")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    with _awake_during_measurement():
        if args.stage in ("all", "timing"):
            _repeat_timing(args.results_dir, args.jobs)
        if args.stage in ("all", "worst-case"):
            _enumerate_worst_case(args.results_dir)
        if args.stage in ("all", "design-retries"):
            _evaluate_design_retries(args.results_dir)
        write_summaries(args.results_dir)
        _record_recovery_metadata(args.results_dir)


if __name__ == "__main__":
    main()
