"""Resumable Wang–Delage replication and assortment experiment runs."""

import argparse
import csv
import json
import os
import subprocess
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, replace
from itertools import product
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
import pulp

from .calibration import _metadata, _repair_interrupted_append
from .experiment_summary import _read, _write
from .experiments import _Ledger, _awake_during_measurement
from .news_audit import CLOCK_TOLERANCE_SECONDS, THREADS, ClockJump, audited_run, profile_call
from .newsvendor import build_master, load_news_instance
from .newsvendor_benders import solve_benders
from .newsvendor_cg import NewsSolveResult, solve_cg
from .solvers import solve_sparse


ROOT = Path(__file__).resolve().parents[1]
VENDOR_COMMIT = "046e04dcf14763fe1fee22bf562502895fd2d638"
A_SIZES = ((10, 25), (10, 50), (10, 500), (20, 20), (20, 100))
B_SIZES = tuple(product((10, 20, 40), (50, 100, 200)))
A_SEEDS = (1, 2, 3)
B_SEEDS = (1, 2, 3, 4, 5)
A_METHODS = ("direct", "cg", "benders")
B_METHODS = ("B0", "B1", "B2")
RADII = (1.0, 2.0, 5.0)
TIGHTNESS = (0.4, 0.7, 1.0)
PENALTIES = (0.05, 0.1, 0.25, 0.5, 1.0)
PILOT_LIMIT, MEDIAN_LIMIT, A_LIMIT, B_LIMIT = 120.0, 300.0, 600.0, 1800.0
MATCH_TOLERANCE = 1e-6
KEY = ("phase", "n", "N", "seed", "radius", "tightness", "penalty_scale", "method")
RUN_KEY = (*KEY, "attempt")
RUN_FIELDS = (*RUN_KEY, "size", "source_instance", "attempt_reason", "flag", "commit", "threads", "limit",
              "status", "objective", "best_bound", "gap", "time", "model_build_time", "solver_time",
              "overhead_time", "pricing_time", "pricing_share", "pricing_calls", "iterations", "nodes",
              "columns", "full_columns", "x", "z", "error")
CALL_FIELDS = (*RUN_KEY, "commit", "call", "role", "build_time", "solver_time", "overhead_time", "elapsed",
               "clock_jump", "threads")


def _case(phase, n, N, seed, radius, tightness, penalty, method):
    return phase, n, N, seed, radius, tightness, penalty, method


def _reference(n, N, seed, radius):
    suffix = f"_{n}" if n != 10 else ""
    path = ROOT / "vendor" / "2022.0010" / "data" / "1-10" / f"o500{seed}{suffix}.dat"
    return load_news_instance(path, radius=radius, sample_count=N), str(path.relative_to(ROOT))


def _phase_a(instance, method, deadline):
    if method == "benders":
        return solve_benders(instance, time_limit=max(0.0, deadline - perf_counter()), method="dual")
    with profile_call("model_build"):
        model = build_master(instance)
    remaining = max(0.0, deadline - perf_counter())
    if method == "cg":
        result = solve_cg(model, time_limit=remaining, method="ipm")
        if result.best_bound is None:
            # The paper's spending equality and nonnegative leftover cost bound revenue.
            result = replace(result, best_bound=-float(instance.budget * max(instance.revenue / instance.purchase)))
        return result
    result = solve_sparse(model.cost, model.lower, model.upper, model.row_lower, model.row_upper,
                          model.starts, model.indices, model.values, time_limit=remaining,
                          method="ipm", role="direct")
    return NewsSolveResult(result.status, result.objective, result.best_bound,
                           x=None if result.primal is None else result.primal[model.x],
                           iterations=result.iterations, columns=model.full_columns, full_columns=model.full_columns,
                           nodes=result.nodes)


def _execute(key, attempt, reason, limit, commit):
    row = dict(zip(RUN_KEY, (*key, attempt), strict=True))
    phase, n, N, seed, radius, tightness, penalty, method = key
    row.update(size=f"{n}x{N}", attempt_reason=reason, commit=commit, threads=THREADS, limit=limit)
    start = perf_counter()
    try:
        with audited_run() as audit:
            if phase.startswith("A"):
                instance, row["source_instance"] = _reference(n, N, seed, radius)
                result = _phase_a(instance, method, start + limit)
            else:
                from .news_extension import make_extension, solve_extension, solve_saa

                instance, extension = make_extension(n, N, seed, radius, tightness, penalty)
                if method in {"SAA", "mean"}:
                    result = solve_saa(instance, extension, time_limit=max(0.0, start + limit - perf_counter()),
                                       mean_only=method == "mean")
                else:
                    result = solve_extension(instance, extension, method, time_limit=max(0.0, start + limit - perf_counter()))
        objective, bound = result.objective, result.best_bound
        gap = (max(0.0, objective - bound) / max(1.0, abs(objective))
               if objective is not None and bound is not None else None)
        row.update(status=result.status, objective=objective, best_bound=bound, gap=gap,
                   iterations=result.iterations, nodes=result.nodes, columns=result.columns, full_columns=result.full_columns,
                   x=None if result.x is None else json.dumps(result.x.tolist()),
                   z=None if result.z is None else json.dumps(result.z.tolist()))
    except ClockJump as error:
        row.update(status="clock_jump", flag="invalid_timing", error=str(error))
    except (pulp.PulpSolverError, RuntimeError, ValueError) as error:
        row.update(status="error", flag="failed", error=str(error))
    elapsed = perf_counter() - start
    calls = audit.calls
    pricing = [call for call in calls if call.role.startswith("pricing")]
    pricing_time = sum(call.elapsed for call in pricing)
    build_time = sum(call.build_time for call in calls)
    solver_time = sum(call.solver_time for call in calls)
    pricing_compute = sum(call.overhead_time for call in pricing)
    row.update(time=elapsed, model_build_time=build_time, solver_time=solver_time,
               overhead_time=max(0.0, elapsed - build_time - solver_time - pricing_compute),
               pricing_time=pricing_time, pricing_share=pricing_time / elapsed if elapsed else 0.0,
               pricing_calls=len(pricing))
    return row, [{**dict(zip(RUN_KEY, (*key, attempt), strict=True)), "commit": commit,
                  "call": index, **asdict(call)} for index, call in enumerate(calls, 1)]


def _append_calls(path, calls):
    if not calls:
        return
    new = not path.exists() or path.stat().st_size == 0
    with path.open("a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, CALL_FIELDS)
        if new:
            writer.writeheader()
        writer.writerows(calls)
        file.flush()
        os.fsync(file.fileno())


def _effective(rows):
    """Use the latest valid observation for aggregation while retaining all attempts."""
    latest = {}
    for row in rows:
        key = tuple(str(row[col]) for col in KEY)
        previous = latest.get(key)
        if previous is None or row["status"] != "clock_jump" or previous["status"] == "clock_jump":
            latest[key] = row
    return latest


def _batch(pool, results, filename, cases, limit, commit, *, retry_flagged=False):
    ledger = _Ledger(results / filename, RUN_FIELDS, RUN_KEY)
    logged = _effective(ledger.rows.values())
    record_path = results / "news_calls.csv"
    _repair_interrupted_append(record_path)
    attempts = defaultdict(int)
    for row in [*ledger.rows.values(), *_read(record_path)]:
        key = tuple(str(row[col]) for col in KEY)
        attempts[key] = max(attempts[key], int(row["attempt"]))
    pending = {}
    for case in cases:
        key = tuple(str(value) for value in case)
        old = logged.get(key)
        if old is not None and not (retry_flagged and old["status"] == "clock_jump"):
            continue
        attempt = attempts[key] + 1
        reason = "repeat after flagged clock disagreement" if old else "resume missing run" if attempt > 1 else "initial measurement"
        pending[pool.submit(_execute, case, attempt, reason, limit, commit)] = case
    for future in as_completed(pending):
        row, calls = future.result()
        _append_calls(record_path, calls)
        ledger.append(row)
        print(f"{pending[future]} {row['status']} {row['time']:.3f}s", flush=True)
    return _effective(ledger.rows.values())


def _pilot(pool, results, phase, sizes, commit, retry_flagged):
    pilot = f"{phase}_pilot"
    method = "direct" if phase == "A" else "B0"
    tight = "" if phase == "A" else 0.7
    radius = RADII[len(RADII) // 2]
    cases = [_case(pilot, n, N, 1, radius, tight, 1.0, method) for n, N in sizes]
    runs = _batch(pool, results, f"news_pilots_{phase.lower()}.csv", cases, PILOT_LIMIT, commit, retry_flagged=retry_flagged)
    rows = []
    kept = []
    for case in cases:
        row = runs[tuple(str(value) for value in case)]
        time = float(row["time"])
        keep = row["status"] == "optimal" and time <= MEDIAN_LIMIT
        if keep:
            kept.append(case[1:3])
        rows.append(dict(phase=phase, n=case[1], N=case[2], seed=case[3], pilot_limit=PILOT_LIMIT,
                         median_limit=MEDIAN_LIMIT, status=row["status"], time=time,
                         decision="keep" if keep else "drop", reason="baseline certified" if keep else "baseline not certified under pilot"))
    _write(results / f"news_size_decisions_{phase.lower()}.csv", list(rows[0]), rows)
    return kept


def _acceptance(results):
    rows = _effective(_read(results / "replication.csv"))
    retained = {(int(row["n"]), int(row["N"])) for row in _read(results / "news_size_decisions_a.csv")
                if row["decision"] == "keep"}
    checks = []
    for n, N in sorted(retained):
        for seed in A_SEEDS:
            prefix = tuple(str(value) for value in ("A", n, N, seed, RADII[1], "", 1.0))
            direct, cg = (rows.get((*prefix, method), {}) for method in ("direct", "cg"))
            d, c, relative = direct.get("objective"), cg.get("objective"), None
            if direct.get("status") == cg.get("status") == "optimal":
                relative = abs(float(d)-float(c))/max(1.0, abs(float(d)))
            verdict = "inconclusive" if relative is None else "pass" if relative <= MATCH_TOLERANCE else "fail"
            checks.append(dict(n=n, N=N, seed=seed, direct_objective=d, cg_objective=c,
                               relative_difference=relative, tolerance=MATCH_TOLERANCE, verdict=verdict))
    fields = ("n", "N", "seed", "direct_objective", "cg_objective", "relative_difference", "tolerance", "verdict")
    _write(results / "replication_acceptance.csv", fields, checks)
    return len(retained) >= 3 and all(row["verdict"] == "pass" for row in checks)


def _metadata_run(results, commit):
    from .news_extension import BASE_SHORTAGE_RANGE, EXTENSION_STREAM, LISTING_COST_RANGE, SPACE_REQUIREMENT_RANGE
    from .news_oos import OOS_SETTINGS
    from .newsvendor_benders import BENDERS_RELATIVE_GAP
    from .newsvendor_branch import BRANCH_RELATIVE_GAP, INTEGRAL_TOLERANCE, NODE_LIMIT
    from .newsvendor_cg import KKT_SUPPORT_TOLERANCE, PRICING_TOLERANCE, STAGNATION_TOLERANCE

    path = results / "meta.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    setup = dict(upstream_commit=VENDOR_COMMIT, repository="romaobraz04/uncertainty-thesis-tests-1",
                 phase_a_sizes=A_SIZES, phase_b_sizes=B_SIZES, phase_a_seeds=A_SEEDS, phase_b_seeds=B_SEEDS,
                 phase_a_reference="Prefixes of the authors' 500-scenario instances, data/1-10. Radius from the middle B grid value.",
                 radius_values=RADII, tightness_values=TIGHTNESS, penalty_multipliers=PENALTIES,
                 pilot_limit=PILOT_LIMIT, baseline_median_gate=MEDIAN_LIMIT, phase_a_limit=A_LIMIT, phase_b_limit=B_LIMIT,
                 threads=THREADS, clock_tolerance_seconds=CLOCK_TOLERANCE_SECONDS, acceptance_tolerance=MATCH_TOLERANCE,
                 solver_api="Native highspy with sparse CSC input", phase_a_direct_lp="HiGHS IPM",
                 phase_a_cg_lp="HiGHS IPM", phase_a_benders_lp="HiGHS dual simplex",
                 cg_pricing_tolerance=PRICING_TOLERANCE, kkt_support_tolerance=KKT_SUPPORT_TOLERANCE,
                 cg_stagnation_tolerance=STAGNATION_TOLERANCE, benders_gap=BENDERS_RELATIVE_GAP,
                 branch_gap=BRANCH_RELATIVE_GAP, branch_integrality_tolerance=INTEGRAL_TOLERANCE, branch_node_limit=NODE_LIMIT,
                 extension_stream=EXTENSION_STREAM, listing_range=LISTING_COST_RANGE, space_range=SPACE_REQUIREMENT_RANGE,
                 base_shortage_range=BASE_SHORTAGE_RANGE, oos=OOS_SETTINGS,
                 penalty_scope="One middle-radius, middle-shelf slice per retained size and seed. Base multiplier reuses B0 grid designs.")
    pending = path.with_suffix(".json.news.tmp")
    pending.write_text(json.dumps({**_metadata(), **saved, "git_commit": commit, "newsvendor": setup}, indent=2)+"\n", encoding="utf-8")
    pending.replace(path)


def _summaries(results):
    for filename in ("replication", "assortment"):
        rows = list(_effective(_read(results / f"{filename}.csv")).values())
        if not rows:
            continue
        groups = defaultdict(list)
        group_key = ("n", "N", "radius", "tightness", "penalty_scale", "method")
        for r in rows:
            groups[tuple(r[key] for key in group_key)].append(r)
        summary = []
        for key, group in sorted(groups.items()):
            finished = [r for r in group if r["status"] in {"optimal", "heuristic"}]
            censored = [r for r in group if r["status"] == "time_limit"]
            times = [float(r["time"]) for r in finished]
            par = times + [2*float(r["limit"]) for r in censored]
            gaps = [float(r["gap"]) for r in group if r["status"] != "clock_jump" and r["gap"]]
            shares = [float(r["pricing_share"]) for r in (*finished, *censored)]
            summary.append({**dict(zip(group_key, key, strict=True)), "runs":len(group), "finished":len(finished),
                            "censored":len(censored), "other":len(group)-len(finished)-len(censored),
                            "median_finished_time":median(times) if times else None,
                            "par2":sum(par)/len(par) if par else None, "median_gap":median(gaps) if gaps else None,
                            "median_pricing_share":median(shares) if shares else None})
        _write(results / f"summary_{filename}.csv", list(summary[0]), summary)
        indexed = {tuple(r[k] for k in KEY if k!="method") + (r["method"],):r for r in rows}
        paired = []
        for r in rows:
            base_method = "direct" if r["phase"]=="A" else "B0"
            if r["method"] == base_method:
                continue
            base = indexed.get(tuple(r[k] for k in KEY if k!="method") + (base_method,))
            if base is None:
                continue
            ratio = None
            if base["status"]=="optimal" and r["status"] in {"optimal","heuristic"} and float(r["time"])>0:
                ratio=float(base["time"])/float(r["time"])
            regret = None
            if base["status"]=="optimal" and base["objective"] and r["objective"]:
                regret=float(r["objective"])-float(base["objective"])
            paired.append({**{k:r[k] for k in KEY}, "baseline":base_method, "baseline_status":base["status"],
                           "method_status":r["status"], "baseline_time":base["time"], "method_time":r["time"],
                           "baseline_objective":base["objective"], "method_objective":r["objective"],
                           "baseline_gap":base["gap"], "method_gap":r["gap"],
                           "paired_speedup":ratio, "objective_regret":regret})
            if r["phase"] == "A" and r["method"] == "cg":
                benders = indexed.get(tuple(r[k] for k in KEY if k!="method") + ("benders",))
                if benders is not None:
                    b_ratio = (float(benders["time"])/float(r["time"])
                               if r["status"] == benders["status"] == "optimal" else None)
                    b_regret = (float(r["objective"]) - float(benders["objective"])
                                if benders["status"] == "optimal" and r["objective"] else None)
                    paired.append({**paired[-1], "baseline":"benders", "baseline_status":benders["status"],
                                   "baseline_time":benders["time"], "baseline_objective":benders["objective"],
                                   "baseline_gap":benders["gap"], "paired_speedup":b_ratio, "objective_regret":b_regret})
        if paired:
            _write(results / f"paired_{filename}.csv", list(paired[0]), paired)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("a", "b", "sensitivity", "all", "summary"), default="all")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--retry-flagged", action="store_true")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    results = args.results_dir
    results.mkdir(parents=True, exist_ok=True)
    if args.phase == "summary":
        _summaries(results)
        return
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    _metadata_run(results, commit)
    with _awake_during_measurement(), ProcessPoolExecutor(max_workers=args.jobs) as pool:
        if args.phase in {"a", "all"}:
            sizes = _pilot(pool, results, "A", A_SIZES, commit, args.retry_flagged)
            cases = [_case("A", n, N, seed, RADII[1], "", 1.0, method) for (n,N),seed,method in product(sizes,A_SEEDS,A_METHODS)]
            _batch(pool, results, "replication.csv", cases, A_LIMIT, commit, retry_flagged=args.retry_flagged)
        accepted = _acceptance(results)
        _summaries(results)
        if args.phase in {"b", "sensitivity", "all"}:
            if not accepted:
                raise RuntimeError("Replication acceptance is incomplete. See replication_acceptance.csv.")
            sizes = _pilot(pool, results, "B", B_SIZES, commit, args.retry_flagged)
            if args.phase != "sensitivity":
                cases = [_case("B", n,N,seed,radius,tight,1.0,method)
                         for (n,N),seed,radius,tight,method in product(sizes,B_SEEDS,RADII,TIGHTNESS,B_METHODS)]
                _batch(pool, results, "assortment.csv", cases, B_LIMIT, commit, retry_flagged=args.retry_flagged)
                _summaries(results)
            sensitivity = [_case("P", n,N,seed,RADII[1],TIGHTNESS[1],penalty,"B0")
                           for (n,N),seed,penalty in product(sizes,B_SEEDS,PENALTIES[:-1])]
            _batch(pool, results, "news_penalty_sensitivity.csv", sensitivity, B_LIMIT, commit,
                   retry_flagged=args.retry_flagged)


if __name__ == "__main__":
    main()
