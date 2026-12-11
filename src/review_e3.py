"""Reprice saved E3 designs to audit their transportation and shortage costs."""

import argparse
import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import combinations
from pathlib import Path
from time import perf_counter

import numpy as np
import pulp

from .experiment_summary import E3_KEY, _e3_evaluations, _range_fields, _ranges, _read, _write
from .experiments import TIME_LIMIT, _Ledger, _awake_during_measurement
from .instance import generate_instance
from .robustness_experiment import SHORTAGE_TOL, _fixed_recourse, sampled_demands
from .separation import separate
from .solvers import TimeLimitReached


GROUP_KEYS = ("I", "J", "gamma_design", "evaluation", "gamma_eval")
COMPONENTS = ("opening_cost", "capacity_cost", "first_stage_cost", "transport_cost",
              "shortage_penalty", "recourse_cost")
STATS = ("mean_total_cost", "std_total_cost", "p95_total_cost", "shortage_frequency")
METRICS = (*COMPONENTS, *STATS)
FIELDS = (*E3_KEY, "status", "design_status", "method", "sample_count", *METRICS,
          *(f"replay_{name}" for name in STATS), "cost_match", "shortage_match", "replay_time", "error")


def _enumerated_components(instance, lp, shortage, gamma, deadline):
    """Use the original enumeration order and select its first maximizing result."""
    worst = -np.inf
    best_penalty = 0.0
    had_shortage = False
    for members in combinations(range(instance.J), gamma):
        if perf_counter() >= deadline:
            raise TimeLimitReached("review_e3_enumeration")
        selected = list(members)
        demand = instance.dbar.copy()
        demand[selected] += instance.dhat[selected]
        value, u = lp.solve(demand, shortage)
        if value > worst:
            worst = value
            best_penalty = float(instance.p @ u)
            had_shortage = bool(np.any(u > SHORTAGE_TOL))
    return np.array([worst]), np.array([best_penalty]), np.array([had_shortage])


def _components(instance, z, lp, shortage, cell, deadline):
    evaluation = cell["evaluation"]
    if evaluation == "worst_case":
        gamma = int(cell["gamma_eval"])
        if cell.get("method") == "maximal_scenario_enumeration":
            return _enumerated_components(instance, lp, shortage, gamma, deadline)
        worst = separate(instance, z, gamma, time_limit=deadline - perf_counter())
        demands = (instance.demand(worst.g),)
    elif evaluation == "nominal":
        demands = (instance.dbar,)
    else:
        demands = sampled_demands(instance, int(cell["seed"]), evaluation,
                                  sample_count=int(cell["sample_count"]))

    values = np.empty(len(demands))
    penalties = np.empty(len(demands))
    acts_short = np.empty(len(demands), dtype=bool)
    for index, demand in enumerate(demands):
        if perf_counter() >= deadline:
            raise TimeLimitReached("review_e3_recourse")
        values[index], u = lp.solve(demand, shortage)
        penalties[index] = instance.p @ u
        acts_short[index] = np.any(u > SHORTAGE_TOL)
    return values, penalties, acts_short


def _price_cell(cell, design, time_limit):
    """Recover cost components for the saved outcome of one design and sampling cell."""
    started = perf_counter()
    instance = generate_instance(int(cell["I"]), int(cell["J"]), int(cell["seed"]))
    y = np.array(json.loads(design["y"]))
    z = np.array(json.loads(design["z"]))
    capacity, first_stage, lp, shortage = _fixed_recourse(instance, y, z)
    row = {name: cell[name] for name in (*E3_KEY, "design_status", "sample_count", *STATS)}
    row.update(status="matched", method=cell.get("method") or "stored_evaluation_replay",
               opening_cost=float(instance.f @ y), capacity_cost=float(instance.a @ capacity),
               first_stage_cost=first_stage, recourse_cost=float(cell["mean_total_cost"]) - first_stage)
    try:
        values, penalties, acts_short = _components(instance, z, lp, shortage, cell, started + time_limit)
        if len(values) != int(cell["sample_count"]):
            raise ValueError("Replay produced a different sample count")
        total = first_stage + values
        replay = dict(mean_total_cost=float(total.mean()), std_total_cost=float(total.std()),
                      p95_total_cost=float(np.percentile(total, 95)), shortage_frequency=float(acts_short.mean()))
        row.update({f"replay_{name}": value for name, value in replay.items()})
        cost_match = all(np.isclose(float(cell[name]), replay[name], atol=1e-7, rtol=1e-9) for name in STATS[:-1])
        shortage_match = np.isclose(float(cell["shortage_frequency"]), replay["shortage_frequency"], atol=1e-7, rtol=1e-9)
        row.update(cost_match=int(cost_match), shortage_match=int(shortage_match))
        if cost_match:
            row.update(transport_cost=float((values - penalties).mean()), shortage_penalty=float(penalties.mean()))
            if not shortage_match:
                row.update(status="shortage_differs", error="Stored cost matched but replay showed different shortage frequency")
        else:
            row.update(status="cost_differs", error="Replay cost statistics disagree with the saved evaluation")
    except TimeLimitReached as error:
        row.update(status="time_limit", error=str(error))
    except (pulp.PulpSolverError, ValueError, RuntimeError) as error:
        row.update(status="error", error=str(error))
    row["replay_time"] = perf_counter() - started
    return row


def _write_summary(results, rows):
    groups = defaultdict(list)
    for row in rows:
        key = tuple(row[name] for name in GROUP_KEYS)
        groups[key].append(row)
    fields = (*GROUP_KEYS, "observations", "component_observations", "time_limited_designs",
              "shortage_mismatches", *_range_fields(METRICS))
    records = []
    for key, group in sorted(groups.items(), key=lambda item: tuple(
        int(value) if value.isdigit() else value for value in item[0]
    )):
        record = dict(zip(GROUP_KEYS, key, strict=True))
        record.update(observations=len(group), component_observations=sum(bool(r.get("transport_cost")) for r in group),
                      time_limited_designs=sum(r["design_status"] == "time_limit" for r in group),
                      shortage_mismatches=sum(r.get("shortage_match") == "0" for r in group))
        records.append({**record, **_ranges(group, METRICS)})
    _write(results / "review_e3_summary.csv", fields, records)


def build_cost_review(results: Path, jobs: int) -> None:
    """Resume the recorded audit cells, using the authoritative E3 evaluation overlay."""
    saved = _e3_evaluations(results)
    if not saved:
        raise ValueError("No saved E3 evaluations were found")
    source_key = ("I", "J", "gamma", "seed")
    originals = {tuple(r[k] for k in source_key): r for name in ("e2_runs.csv", "e3_runs.csv")
                 for r in _read(results / name) if r["algorithm"] == "ccg"}
    retries = {tuple(r[k] for k in source_key): r for r in _read(results / "e2_timing_retries.csv")
               if r["algorithm"] == "ccg"}
    ledger = _Ledger(results / "review_e3_costs.csv", FIELDS, E3_KEY)
    tasks = []
    for row in sorted(saved, key=lambda r: r.get("method") != "maximal_scenario_enumeration"):
        key = tuple(row[name] for name in E3_KEY)
        if ledger.get(key) is None:
            design = (retries if row.get("retried_design") == "1" else originals)[key[:4]]
            if row["design_status"] != design["status"] or row["design_gap"] != design["gap"]:
                raise ValueError(f"Design provenance does not agree for {key}")
            tasks.append((row, design))
    if tasks:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            pending = [pool.submit(_price_cell, row, design, TIME_LIMIT) for row, design in tasks]
            for future in as_completed(pending):
                record = future.result()
                ledger.append(record)
                if record["status"] != "matched" or len(ledger.rows) % 20 == 0:
                    print(f"{len(ledger.rows)}/{len(saved)} E3 audit cells, latest status {record['status']}", flush=True)
    _write_summary(results, _read(results / "review_e3_costs.csv"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    parser.add_argument("--jobs", type=int, default=5)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    with _awake_during_measurement():
        build_cost_review(args.results_dir, args.jobs)


if __name__ == "__main__":
    main()
