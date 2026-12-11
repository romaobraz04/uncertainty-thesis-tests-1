"""Summarize completed experiment runs without solving any optimization models."""

import csv
from collections import defaultdict
from math import isfinite
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile


SEED_COUNT = 5
CERTIFIED = {"optimal", "converged"}
E1_METHODS = ("deterministic_equivalent", "benders", "ccg")
E1_PAIRS = (
    ("benders", "deterministic_equivalent", "benders_vs_de"),
    ("ccg", "deterministic_equivalent", "ccg_vs_de"),
    ("benders", "ccg", "benders_vs_ccg"),
)
E2_METRICS = (
    "optimal_value", "incumbent_value", "gap", "iterations", "total_time", "master_time",
    "separation_time", "final_master_rows", "final_master_cols",
)
E3_METRICS = (
    "design_gap", "sample_count", "mean_total_cost", "std_total_cost", "p95_total_cost",
    "shortage_frequency", "evaluation_time",
)
E2_KEY = ("algorithm", "I", "J", "gamma", "seed")
E3_KEY = ("I", "J", "gamma_design", "seed", "evaluation", "gamma_eval")


def _read(path: Path) -> list[dict[str, str]]:
    """Read complete CSV records, including files still being populated."""
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as file:
        return [row for row in csv.DictReader(file) if None not in row.values()]


def _overlay(rows: list[dict[str, str]], replacements: list[dict[str, str]],
             fields: tuple[str, ...]) -> list[dict[str, str]]:
    """Use replacement records for matching keys and retain their provenance."""
    def key(row):
        return tuple(row[field] for field in fields)

    by_key = {key(row): row for row in rows}
    by_key.update({key(row): {**row, "replacement": "1"} for row in replacements})
    return list(by_key.values())


def _write(path: Path, fields: list[str], rows: list[dict]) -> None:
    """Replace a summary only after writing its complete contents."""
    with NamedTemporaryFile(dir=path.parent, delete=False, newline="", encoding="utf-8", mode="w") as file:
        temp = Path(file.name)
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def _number(row: dict[str, str], field: str) -> float | None:
    """Read a usable numeric measurement, treating empty and infinite values as missing."""
    value = row.get(field)
    if value in (None, ""):
        return None
    number = float(value)
    return number if isfinite(number) else None


def _range_fields(metrics: tuple[str, ...]) -> list[str]:
    return [f"{metric}_{stat}" for metric in metrics for stat in ("median", "min", "max")]


def _ranges(rows: list[dict], metrics: tuple[str, ...]) -> dict:
    result = {}
    for metric in metrics:
        values = [value for row in rows if (value := _number(row, metric)) is not None]
        if values:
            result.update({f"{metric}_median": median(values), f"{metric}_min": min(values),
                           f"{metric}_max": max(values)})
    return result


def _summary_e1(rows: list[dict]) -> tuple[list[str], list[dict]]:
    by_case = defaultdict(dict)
    for row in rows:
        by_case[int(row["gamma"]), int(row["seed"])][row["algorithm"]] = row

    fields = ["gamma", "expected_instances", "instances_with_all_runs", "instances_all_converged"]
    for method in E1_METHODS:
        fields.extend((f"{method}_runs", f"{method}_converged"))
    for _, _, label in E1_PAIRS:
        fields.extend((f"{label}_compared", f"{label}_median_relative_difference",
                       f"{label}_min_relative_difference", f"{label}_max_relative_difference"))

    result = []
    budgets = range(4)
    for gamma in (*budgets, "all"):
        cases = [runs for (budget, _), runs in by_case.items() if gamma == "all" or gamma == budget]
        values = [
            {method: value for method, row in runs.items()
             if row["status"] in CERTIFIED and (value := _number(row, "optimal_value")) is not None}
            for runs in cases
        ]
        summary = {
            "gamma": gamma,
            "expected_instances": SEED_COUNT * (len(budgets) if gamma == "all" else 1),
            "instances_with_all_runs": sum(all(method in runs for method in E1_METHODS) for runs in cases),
            "instances_all_converged": sum(all(method in case for method in E1_METHODS) for case in values),
        }
        for method in E1_METHODS:
            summary[f"{method}_runs"] = sum(method in runs for runs in cases)
            summary[f"{method}_converged"] = sum(method in case for case in values)
        for method, reference, label in E1_PAIRS:
            differences = [abs(case[method] - case[reference]) / max(1.0, abs(case[reference]))
                           for case in values if method in case and reference in case]
            summary[f"{label}_compared"] = len(differences)
            summary[f"{label}_median_relative_difference"] = median(differences) if differences else None
            summary[f"{label}_min_relative_difference"] = min(differences, default=None)
            summary[f"{label}_max_relative_difference"] = max(differences, default=None)
        result.append(summary)
    return fields, result


def _summary_e2(rows: list[dict]) -> tuple[list[str], list[dict]]:
    grouped = defaultdict(dict)
    for row in rows:
        key = (int(row["I"]), int(row["J"]), int(row["gamma"]), row["algorithm"])
        grouped[key][int(row["seed"])] = row

    fields = ["I", "J", "gamma", "algorithm", "expected_seeds", "completed_runs", "converged_runs",
              "time_limited_runs", "other_runs", "priced_incumbents", "timing_retries", *_range_fields(E2_METRICS)]
    result = []
    for (facilities, customers, gamma, algorithm), by_seed in sorted(grouped.items()):
        runs = list(by_seed.values())
        converged = sum(row["status"] in CERTIFIED for row in runs)
        limited = sum(row["status"] == "time_limit" for row in runs)
        result.append({
            "I": facilities, "J": customers, "gamma": gamma, "algorithm": algorithm,
            "expected_seeds": SEED_COUNT, "completed_runs": len(runs), "converged_runs": converged,
            "time_limited_runs": limited, "other_runs": len(runs) - converged - limited,
            "priced_incumbents": sum(_number(row, "incumbent_value") is not None for row in runs),
            "timing_retries": sum(row.get("replacement") == "1" for row in runs),
            **_ranges(runs, E2_METRICS),
        })
    return fields, result


def _summary_e3(rows: list[dict]) -> tuple[list[str], list[dict]]:
    grouped = defaultdict(dict)
    for row in rows:
        key = (int(row["I"]), int(row["J"]), int(row["gamma_design"]), row["evaluation"],
               int(row["gamma_eval"]) if row["gamma_eval"] else 0)
        grouped[key][int(row["seed"])] = row

    fields = ["I", "J", "gamma_design", "evaluation", "gamma_eval", "expected_seeds", "completed_evaluations",
              "successful_evaluations", "time_limited_evaluations", "other_evaluations",
              "converged_designs", "time_limited_designs", "enumerated_recoveries", "retried_designs",
              *_range_fields(E3_METRICS)]
    result = []
    for (facilities, customers, gamma, evaluation, gamma_eval), by_seed in sorted(grouped.items()):
        evaluations = list(by_seed.values())
        successful = sum(row["status"] in CERTIFIED for row in evaluations)
        limited = sum(row["status"] == "time_limit" for row in evaluations)
        result.append({
            "I": facilities, "J": customers, "gamma_design": gamma, "evaluation": evaluation,
            "gamma_eval": gamma_eval if evaluation == "worst_case" else "", "expected_seeds": SEED_COUNT,
            "completed_evaluations": len(evaluations), "successful_evaluations": successful,
            "time_limited_evaluations": limited, "other_evaluations": len(evaluations) - successful - limited,
            "converged_designs": sum(row.get("design_status") in CERTIFIED for row in evaluations),
            "time_limited_designs": sum(row.get("design_status") == "time_limit" for row in evaluations),
            "enumerated_recoveries": sum(row.get("method") == "maximal_scenario_enumeration" for row in evaluations),
            "retried_designs": sum(row.get("retried_design") == "1" for row in evaluations),
            **_ranges(evaluations, E3_METRICS),
        })
    return fields, result


def _e3_evaluations(results_dir: Path) -> list[dict]:
    """Use a certified replacement design only after its full evaluation is available."""
    original = _overlay(_read(results_dir / "e3_evaluations.csv"),
                        _read(results_dir / "e3_worst_case_recovery.csv"), E3_KEY)
    retries = _read(results_dir / "e3_design_retries.csv")
    expected_cells, finished_cells = defaultdict(set), defaultdict(set)
    for row in original:
        key = tuple(row[field] for field in E3_KEY)
        expected_cells[key[:4]].add(key[4:])
    for row in retries:
        if row["status"] in CERTIFIED:
            key = tuple(row[field] for field in E3_KEY)
            finished_cells[key[:4]].add(key[4:])
    complete = {design for design, cells in expected_cells.items() if cells == finished_cells[design]}
    return _overlay(original, [{**row, "retried_design": "1"} for row in retries
                               if tuple(row[field] for field in E3_KEY[:4]) in complete], E3_KEY)


def write_summaries(results_dir: Path) -> None:
    """Regenerate summaries with available retries and recoveries by key."""
    tables = (
        ("e1", _read(results_dir / "e1_runs.csv"), _summary_e1),
        ("e2", _overlay(_read(results_dir / "e2_runs.csv"),
                        _read(results_dir / "e2_timing_retries.csv"), E2_KEY), _summary_e2),
        ("e3", _e3_evaluations(results_dir), _summary_e3),
    )
    results_dir.mkdir(parents=True, exist_ok=True)
    for name, runs, summarize in tables:
        fields, rows = summarize(runs)
        _write(results_dir / f"summary_{name}.csv", fields, rows)
