"""Resume newsvendor out-of-sample comparisons on common demand draws."""

import argparse
import json
import subprocess
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import product
from pathlib import Path
from time import perf_counter

import numpy as np

from .experiment_summary import _range_fields, _ranges, _read, _write
from .experiments import _Ledger, _awake_during_measurement
from .news_audit import ClockJump, audited_run
from .news_experiments import B_LIMIT, MATCH_TOLERANCE, ROOT, _batch, _case, _effective
from .news_extension import make_extension
from .news_oos import OOS_SETTINGS, SAMPLERS, evaluate_oos, prepare_oos


CASE_FIELDS = ("n", "N", "seed", "radius", "tightness", "penalty_scale")
OOS_METHODS = ("DR", "SAA", "mean")
OOS_KEY = (*CASE_FIELDS, "method", "sampler", "attempt")
OOS_METRICS = (
    "mean_profit", "std", "lower_tail_average", "mean_regret", "p95_regret", "tail_regret", "listing_cost",
    "purchase_cost", "first_stage_cost", "shortage_cost", "leftover_cost", "revenue", "stockout_rate",
    "stockout_rate_listed", "spoilage_rate", "assortment_size",
)
OOS_FIELDS = (
    *OOS_KEY, "status", "flag", "attempt_reason", "evaluation_commit", "evaluation_time", "source_signature",
    "source_phase", "source_method", "source_attempt", "source_commit", "source_objective", "source_gap", "x", "z",
    "regret_reference", "draws", "box_support", "empirical_outside_box", "wasserstein_lower_bound",
    "wasserstein_upper_bound", "wasserstein_membership", "saa_membership", "deterministic_membership",
    "design_membership", *OOS_METRICS, "error",
)
COMPARISONS = set(product(OOS_METHODS, SAMPLERS))


def _design_case(row):
    return tuple(convert(row[key]) for key, convert in zip(CASE_FIELDS, (int, int, int, float, float, float), strict=True))


def _certified(row):
    return bool(row and row["status"] == "optimal" and row.get("x") and row.get("z") and row.get("objective") not in (None, ""))


def _select_dr(results):
    """Use certified DR designs and retain the baseline row for shared unit penalties."""
    grouped = defaultdict(dict)
    for row in _effective(_read(results / "news_penalty_sensitivity.csv")).values():
        if row["phase"] == "P":
            grouped[_design_case(row)][row["method"]] = row
    for row in _effective(_read(results / "assortment.csv")).values():
        if row["phase"] == "B":
            case = _design_case(row)
            if _certified(row) or not _certified(grouped[case].get(row["method"])):
                grouped[case][row["method"]] = row
    selected = {}
    for key, methods in grouped.items():
        b0, b2 = (methods.get(method) for method in ("B0", "B2"))
        if not _certified(b0):
            selected[key] = b2 if _certified(b2) else None
        elif not _certified(b2):
            selected[key] = b0
        else:
            value0, value2 = float(b0["objective"]), float(b2["objective"])
            tolerance = MATCH_TOLERANCE * max(1.0, abs(value0), abs(value2))
            selected[key] = b2 if value2 < value0 - tolerance else b0
    return selected


def _comparator_case(case, method):
    n, N, seed, _, tightness, penalty = case
    return _case("O", n, N, seed, 0.0, tightness, penalty, method)


def _source_signature(designs):
    return json.dumps([[str(row[name]) for name in ("phase", "method", "commit", "attempt")]
                       for row in designs.values()], separators=(",", ":"))


def _source_fields(source):
    return {f"source_{name}": source[name] for name in ("phase", "method", "attempt", "commit", "objective", "gap")}


def _measure_case(case, sources, prepared):
    if isinstance(prepared, ClockJump):
        raise prepared
    instance, extension = make_extension(*case)
    designs = {method: tuple(np.asarray(json.loads(source[name]), dtype=float) for name in ("x", "z"))
               for method, source in sources.items()}
    return evaluate_oos(instance, extension, case[2], designs, prepared=prepared)


def _geometry_measurements(geometry, jobs, commit):
    """Keep the shared scenario draws and membership calculations local to one worker."""
    n, N, seed = geometry
    try:
        with audited_run():
            instance, _ = make_extension(n, N, seed, 0.0, 1.0)
            prepared = prepare_oos(instance, seed)
    except ClockJump as error:
        prepared = error
    records = []
    for case, sources, signature, attempt, reason, missing in jobs:
        started = perf_counter()
        status, flag, error = "ok", "", ""
        try:
            with audited_run():
                measurements = _measure_case(case, sources, prepared)
        except ClockJump as exc:
            status, flag, error = "clock_jump", "invalid_timing", str(exc)
            measurements = [dict(method=method, sampler=sampler) for method, sampler in sorted(missing)]
        elapsed = perf_counter() - started
        for row in measurements:
            method, sampler = row["method"], row["sampler"]
            if (method, sampler) not in missing:
                continue
            source = sources[method]
            records.append({**dict(zip(CASE_FIELDS, case, strict=True)), **row, **_source_fields(source),
                            "attempt": attempt, "status": status, "flag": flag, "attempt_reason": reason,
                            "evaluation_commit": commit, "evaluation_time": elapsed, "source_signature": signature,
                            "x": source["x"], "z": source["z"], "error": error,
                            "regret_reference": "best realized profit across paired DR, SAA and mean designs"})
    return records


def _next_attempt(old, signature, retry_flagged):
    if not old:
        return 1, "initial evaluation", COMPARISONS
    attempt = max(int(row["attempt"]) for row in old)
    latest = [row for row in old if int(row["attempt"]) == attempt]
    if latest[0]["source_signature"] != signature:
        return attempt + 1, "certified design sources changed", COMPARISONS
    if any(row["status"] == "clock_jump" for row in latest):
        if retry_flagged:
            return attempt + 1, "repeat after flagged clock disagreement", COMPARISONS
        return attempt, "invalid timing retained", set()
    complete = {(row["method"], row["sampler"]) for row in latest}
    return attempt, "resume unfinished evaluation", COMPARISONS - complete


def _effective_oos(rows):
    """Keep each case paired by only summarizing complete valid batches."""
    runs = defaultdict(list)
    for row in rows:
        if row["status"] == "ok":
            runs[(*_design_case(row), int(row["attempt"]))].append(row)
    latest = {}
    for key, group in sorted(runs.items()):
        if {(row["method"], row["sampler"]) for row in group} == COMPARISONS:
            latest[key[:-1]] = group
    return latest


def _summaries(results, paired):
    groups, comparisons = defaultdict(list), []
    group_fields = ("n", "N", "radius", "tightness", "penalty_scale", "method", "sampler")
    for key, rows in sorted(paired.items()):
        for row in rows:
            groups[tuple(str(row[field]) for field in group_fields)].append(row)
        by_method = {(row["method"], row["sampler"]): row for row in rows}
        for sampler in SAMPLERS:
            dr, saa = by_method["DR", sampler], by_method["SAA", sampler]
            dr_z = np.asarray(json.loads(dr["z"])) > 0.5
            saa_z = np.asarray(json.loads(saa["z"])) > 0.5
            dr_x, saa_x = (np.asarray(json.loads(row["x"])) for row in (dr, saa))
            comparisons.append({
                **dict(zip(CASE_FIELDS, key, strict=True)), "sampler": sampler, "dr_method": dr["source_method"],
                "dr_assortment_size": dr["assortment_size"], "saa_assortment_size": saa["assortment_size"],
                "assortment_hamming": int(np.count_nonzero(dr_z != saa_z)),
                "order_l1_difference": float(np.abs(dr_x - saa_x).sum()),
                **{f"{name}_dr_minus_saa": float(dr[name]) - float(saa[name])
                   for name in ("mean_profit", "lower_tail_average", "mean_regret", "tail_regret", "stockout_rate", "spoilage_rate")},
            })
    summary = [{**dict(zip(group_fields, key, strict=True)), "evaluated_seeds": len(rows),
                **_ranges(rows, OOS_METRICS)} for key, rows in sorted(groups.items())]
    _write(results / "summary_news_oos.csv", [*group_fields, "evaluated_seeds", *_range_fields(OOS_METRICS)], summary)
    fields = (*CASE_FIELDS, "sampler", "dr_method", "dr_assortment_size", "saa_assortment_size", "assortment_hamming",
              "order_l1_difference", *(f"{name}_dr_minus_saa" for name in (
                  "mean_profit", "lower_tail_average", "mean_regret", "tail_regret", "stockout_rate", "spoilage_rate")))
    _write(results / "paired_news_oos.csv", list(fields), comparisons)


def _run(results, commit, jobs, retry_flagged):
    selected = _select_dr(results)
    comparator_cases = sorted({_comparator_case(case, method) for case, dr in selected.items() if dr is not None
                               for method in OOS_METHODS[1:]})
    ledger = _Ledger(results / "news_oos.csv", OOS_FIELDS, OOS_KEY)
    history = defaultdict(list)
    for row in ledger.rows.values():
        history[_design_case(row)].append(row)
    pending, selection = defaultdict(list), []
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        comparators = _batch(pool, results, "news_comparators.csv", comparator_cases, B_LIMIT, commit, retry_flagged=retry_flagged)
        for case, dr in sorted(selected.items()):
            sources = {"DR": dr, **{method: comparators.get(tuple(map(str, _comparator_case(case, method))))
                                   for method in OOS_METHODS[1:]}}
            unavailable = [method for method, source in sources.items() if not _certified(source)]
            details = {**dict(zip(CASE_FIELDS, case, strict=True)), "dr_method": dr["method"] if dr else "",
                       **{f"{method}_status": row["status"] if row else "unavailable" for method, row in sources.items()}}
            selection.append({**details, "skipped_reason": "no certified " + ", ".join(unavailable) if unavailable else ""})
            if unavailable:
                continue
            signature = _source_signature(sources)
            attempt, reason, missing = _next_attempt(history[case], signature, retry_flagged)
            if missing:
                pending[case[:3]].append((case, sources, signature, attempt, reason, missing))
        futures = {pool.submit(_geometry_measurements, geometry, tasks, commit): geometry for geometry, tasks in pending.items()}
        for future in as_completed(futures):
            rows = future.result()
            for row in rows:
                ledger.append(row)
            print(f"OOS {futures[future]} saved {len(rows)} rows", flush=True)
    valid = _effective_oos(ledger.rows.values())
    for row in selection:
        row["evaluated"] = _design_case(row) in valid
    fields = (*CASE_FIELDS, "dr_method", *(f"{method}_status" for method in OOS_METHODS), "skipped_reason", "evaluated")
    _write(results / "news_oos_selection.csv", list(fields), selection)
    _summaries(results, valid)
    return len(valid), len(selection)


def _metadata(results, commit):
    path = results / "meta.json"
    metadata = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    metadata["newsvendor_oos"] = {**OOS_SETTINGS, "evaluation_commit": commit,
                                   "comparator_radius": 0.0, "dr_tie_tolerance": MATCH_TOLERANCE}
    temporary = path.with_suffix(".json.oos.tmp")
    temporary.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--retry-flagged", action="store_true")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    args.results_dir.mkdir(parents=True, exist_ok=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    with _awake_during_measurement():
        evaluated, eligible = _run(args.results_dir, commit, args.jobs, args.retry_flagged)
        _metadata(args.results_dir, commit)
    print(f"OOS complete paired designs: {evaluated}/{eligible}")


if __name__ == "__main__":
    main()
