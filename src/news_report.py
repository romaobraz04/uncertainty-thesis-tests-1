"""Write the newsvendor report from available experiment CSVs."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

from .experiment_summary import _read, _write
from .news_experiments import KEY, ROOT, _effective


def _fraction(values, predicate):
    return f"{sum(predicate(value) for value in values)}/{len(values)}"


def _size_key(size):
    return tuple(map(int, size.split("x")))


def _replication(results):
    checks = _read(results / "replication_acceptance.csv")
    if not checks:
        return "No replication result has been certified."
    matched = [r for r in checks if r["verdict"] == "pass"]
    paired = _read(results / "paired_replication.csv")
    if not matched:
        return "The replication acceptance check remains incomplete. [Acceptance](../results/replication_acceptance.csv)"
    difference = max(float(r["relative_difference"]) for r in matched)
    rows = list(_effective(_read(results / "replication.csv")).values())
    groups = defaultdict(dict)
    for r in rows:
        if r["status"] == "optimal":
            groups[r["size"], r["seed"]][r["method"]] = r
    tables = ["| Items × samples | Direct s | CG s | Benders s | CG pricing s (share) | Benders pricing s (share) |",
              "|---|---:|---:|---:|---:|---:|"]
    slowest = []
    for size in sorted({key[0] for key in groups}, key=_size_key):
        group = [pack for (dimension, seed), pack in groups.items() if dimension == size]
        medians = [[float(x[method]["time"]) for x in group if method in x]
                   for method in ("direct", "cg", "benders")]
        if all(medians) and median(medians[1]) > max(median(medians[0]), median(medians[2])):
            slowest.append(size.replace("x", "×"))
        cells = [f"{median(values):.2f}" if values else "—" for values in medians]
        for method in ("cg", "benders"):
            measured = [x[method] for x in group if method in x]
            if measured:
                seconds = median(float(r["pricing_time"]) for r in measured)
                share = median(float(r["pricing_share"]) for r in measured)
                cells.append(f"{seconds:.2f} ({share:.1%})")
            else:
                cells.append("—")
        tables.append(f"| {size} | " + " | ".join(cells) + " |")
    direct_pairs = [float(r["paired_speedup"]) for r in paired
                    if r["method"] == "cg" and r["baseline"] == "direct" and r["paired_speedup"]]
    benders_pairs = [float(group["benders"]["time"]) / float(group["cg"]["time"])
                     for group in groups.values() if "benders" in group and "cg" in group]
    pilot = _read(results / "news_size_decisions_a.csv")
    dropped = [f"{r['n']}×{r['N']}" for r in pilot if r["decision"] == "drop"]
    scope = f"The pilot dropped {', '.join(dropped)}. " if dropped else ""
    slowdown = f"CG had the slowest median time for {', '.join(slowest)}. " if slowest else ""
    return (f"CG and the direct LP agreed on {len(matched)}/{len(checks)} tested instances. The largest relative "
            f"difference was {difference:.2g}. CG was faster than the direct LP in {_fraction(direct_pairs, lambda x: x > 1)} "
            f"paired solves and faster than Benders in {_fraction(benders_pairs, lambda x: x > 1)}. {scope}{slowdown}"
            "Table entries are medians. "
            "[Acceptance](../results/replication_acceptance.csv) "
            "[Paired comparisons](../results/paired_replication.csv)\n\n" + "\n".join(tables))


def _method_cells(results, paired):
    modes = defaultdict(list)
    fields = ("n", "N", "radius", "tightness", "method")
    for r in paired:
        modes[tuple(r[key] for key in fields)].append(r)
    records = []
    for key, group in sorted(modes.items(), key=lambda pair: (*map(float, pair[0][:-1]), pair[0][-1])):
        ratios = [float(r["paired_speedup"]) for r in group if r["paired_speedup"]]
        regrets = [float(r["objective_regret"]) for r in group if r["objective_regret"]]
        records.append(dict(zip(fields, key, strict=True)) | {
            "paired_finishes": len(ratios), "faster": sum(ratio > 1 for ratio in ratios),
            "speedup_median": median(ratios) if ratios else None,
            "speedup_min": min(ratios, default=None), "speedup_max": max(ratios, default=None),
            "median_objective_regret": median(regrets) if regrets else None,
        })
    if records:
        _write(results / "news_methods_by_cell.csv", list(records[0]), records)
    return records


def _retries(results):
    comparisons = []
    for name in ("replication", "assortment", "news_pilots_a", "news_pilots_b", "news_penalty_sensitivity", "news_comparators"):
        by_key = defaultdict(list)
        for r in _read(results / f"{name}.csv"):
            by_key[tuple(r[key] for key in KEY)].append(r)
        for attempts in by_key.values():
            attempts.sort(key=lambda r: int(r["attempt"]))
            for before, after in zip(attempts, attempts[1:]):
                fields = ("attempt", "attempt_reason", "flag", "status", "time", "objective", "gap", "commit", "error")
                comparisons.append({"ledger": name, **{key:after[key] for key in KEY},
                                    **{f"{tag}_{key}":row[key] for tag, row in (("original", before), ("repeat", after)) for key in fields}})
    if comparisons:
        _write(results / "news_measurement_repeats.csv", list(comparisons[0]), comparisons)
    return comparisons


def _extension(results):
    rows = list(_effective(_read(results / "assortment.csv")).values())
    if not rows:
        return "The assortment grid has no finished measurements."
    group = defaultdict(list)
    for row in rows:
        group[row["size"], row["method"]].append(row)
    table = ["| Items × samples | Method | Finished / logged | Median s | PAR2 s | Pricing s (share) |",
             "|---|---|---:|---:|---:|---:|"]
    for (size, method), items in sorted(group.items(), key=lambda pair: (_size_key(pair[0][0]), pair[0][1])):
        done = [float(r["time"]) for r in items if r["status"] in {"optimal", "heuristic"}]
        costs = done + [2*float(r["limit"]) for r in items if r["status"] == "time_limit"]
        share = [float(r["pricing_share"]) for r in items if r["status"] in {"optimal", "heuristic", "time_limit"}]
        price_times = [float(r["pricing_time"]) for r in items if r["status"] in {"optimal", "heuristic", "time_limit"}]
        elapsed = f"{median(done):.2f}" if done else "—"
        par2 = f"{sum(costs)/len(costs):.2f}" if costs else "—"
        price = f"{median(price_times):.2f} ({median(share):.1%})" if share else "—"
        table.append(f"| {size} | {method} | {len(done)}/{len(items)} | {elapsed} | {par2} | {price} |")
    paired = _read(results / "paired_assortment.csv")
    cells = _method_cells(results, paired)
    b2 = [float(r["paired_speedup"]) for r in paired if r["method"]=="B2" and r["paired_speedup"]]
    b1 = [float(r["paired_speedup"]) for r in paired if r["method"]=="B1" and r["paired_speedup"]]
    b1_regret = [float(r["objective_regret"]) for r in paired if r["method"]=="B1" and r["objective_regret"]]
    b2_regret = [abs(float(r["objective_regret"])) for r in paired if r["method"] == "B2" and r["objective_regret"]]
    kept = _read(results / "news_size_decisions_b.csv")
    wins = [r for r in cells if r["method"] == "B2" and (r["speedup_median"] or 0) > 1]
    labels = [f"({w['n']}, {w['N']}, {float(w['radius']):g}, {w['tightness']})" for w in wins]
    heuristic = f"{median(b1_regret):.2f}" if b1_regret else "unavailable"
    retained = [f"{r['n']}×{r['N']}" for r in kept if r["decision"] == "keep"]
    return (f"The baseline pilot retained {len(retained)}/{len(kept)} sizes ({', '.join(retained)}). B2 was faster in "
            f"{_fraction(b2, lambda x: x > 1)} paired finishes and its maximum absolute objective difference was "
            f"{max(b2_regret, default=0):.2g}. It had higher median paired speed in the following "
            f"(items, samples, radius, shelf ratio) cells. {', '.join(labels) or 'None'}. B1 was faster in "
            f"{_fraction(b1, lambda x: x > 1)}, with median cost regret {heuristic}. "
            "[Per-seed speedups and gaps](../results/paired_assortment.csv) [Cells](../results/news_methods_by_cell.csv) "
            "[Pilot decisions](../results/news_size_decisions_b.csv)\n\n"
            + "\n".join(table))


def _out_of_sample(results):
    groups = defaultdict(dict)
    for row in _read(results / "news_oos.csv"):
        if float(row.get("penalty_scale") or 1.0) != 1.0 or not row.get("mean_profit"):
            continue
        key = tuple(row[name] for name in ("n", "N", "seed", "radius", "tightness", "sampler"))
        groups[key][row["method"]] = row
    data = defaultdict(list)
    for key, group in groups.items():
        if set(group) >= {"DR", "SAA", "mean"}:
            data[key[-1]].append(group)
    if not data:
        return "No complete DR, SAA and mean-demand hold-out comparison is available."
    lines = ["| Sampler | Paired cases | DR − SAA mean profit | DR − SAA lower-tail profit | Mean regret DR / SAA / mean |",
             "|---|---:|---:|---:|---:|"]
    for sampler, items in sorted(data.items()):
        advantage = median(float(r["DR"]["mean_profit"]) - float(r["SAA"]["mean_profit"]) for r in items)
        tail = median(float(r["DR"]["lower_tail_average"]) - float(r["SAA"]["lower_tail_average"]) for r in items)
        regret = " / ".join(f"{median(float(r[name]['mean_regret']) for r in items):.2f}" for name in ("DR", "SAA", "mean"))
        lines.append(f"| {sampler} | {len(items)} | {advantage:+.2f} | {tail:+.2f} | {regret} |")
    designs = [r for r in _read(results / "paired_news_oos.csv")
               if r["sampler"] == "generating" and float(r["penalty_scale"]) == 1.0]
    changed = _fraction(designs, lambda r: int(r["assortment_hamming"]) > 0)
    return (f"DR listings differed from SAA in {changed} cases. Regret uses the best realized profit of the three fixed "
            "designs on each paired draw. The table shows medians across matched cases. The CSV separates purchase, "
            "listing and shortage expenses. Unsold units have zero salvage. Foregone sales on leftovers are recorded "
            "separately. [Hold-out results](../results/news_oos.csv) [Paired designs](../results/paired_news_oos.csv)\n\n"
            + "\n".join(lines))


def _penalties(results):
    measured = _read(results / "news_oos.csv")
    cases = {(r["n"], r["N"], r["seed"], r["radius"], r["tightness"]) for r in measured
             if float(r["penalty_scale"]) < 1 and r["status"] == "ok"}
    rows = defaultdict(list)
    for r in measured:
        key = tuple(r[name] for name in ("n", "N", "seed", "radius", "tightness"))
        if key in cases and r["sampler"] == "shifted_pareto" and r["method"] == "DR" and r["status"] == "ok":
            rows[float(r["penalty_scale"])].append(r)
    sensitivity = [{"penalty_scale":scale, "paired_cases":len(group),
                    "median_mean_regret":median(float(r["mean_regret"]) for r in group),
                    "median_stockout":median(float(r["stockout_rate"]) for r in group),
                    "median_spoilage":median(float(r["spoilage_rate"]) for r in group)}
                   for scale, group in sorted(rows.items())]
    if not sensitivity:
        return "The penalty slice has no completed hold-out measurements."
    _write(results / "summary_news_penalty.csv", list(sensitivity[0]), sensitivity)
    detail = ", ".join(f"{r['penalty_scale']:g}× → {r['median_mean_regret']:.2f}" for r in sensitivity)
    return f"In the middle-radius and middle-shelf penalty slice, shifted-Pareto median DR regret was {detail}. [Penalty slice](../results/summary_news_penalty.csv)"


def _provenance(results):
    repeats = _retries(results)
    path = results / "meta.json"
    if path.exists():
        metadata = json.loads(path.read_text(encoding="utf-8"))
        commits = {r["commit"] for name in ("replication", "assortment", "news_pilots_a", "news_pilots_b", "news_penalty_sensitivity", "news_comparators")
                   for r in _read(results / f"{name}.csv")}
        news = metadata.setdefault("newsvendor", {})
        news["solver_api"] = "Native highspy with sparse CSC input"
        news["measurement_commits"] = sorted(commits)
        temporary = path.with_suffix(".json.news_report.tmp")
        temporary.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)
    return (f"The timing ledger preserves {len(repeats)} repeated measurements with both attempts and the flag reason. "
            "[Repeat audit](../results/news_measurement_repeats.csv) [Per-call timings](../results/news_calls.csv)") if repeats else ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    results = args.results_dir
    provenance = _provenance(results)
    membership_rows = _read(results / "news_oos_membership.csv")
    certified_outside = all(row["dr_population_membership"].startswith("outside") and
                            row["saa_population_membership"].startswith("outside") and
                            row["mean_population_membership"].startswith("outside") for row in membership_rows)
    membership = ("The audit places all test laws outside the fitted sets. It uses marginal Wasserstein lower bounds "
                  "for bounded laws and support violations for the Pareto and outside-box laws. "
                  "[Membership audit](../results/news_oos_membership.csv)") if membership_rows and certified_outside else (
                      "Some design-law memberships await a certificate. [Membership audit](../results/news_oos_membership.csv)"
                      if membership_rows else "Population membership remains unclassified.")
    report = f"""# Distributionally robust newsvendor assortment

## Model

The Phase A model orders before demand and protects expected sales under an event-wise Wasserstein ambiguity set. The order vector has the paper's purchase-budget equality. Affine leftover policies give the sparse LP. Column generation prices missing policy coefficients, uses strategic column selection, and checks KKT feasibility at stalls. Phase B adds listing binaries and a common shelf constraint, charges purchase and shortage costs, and uses zero salvage. Branch-and-price fixes first-stage listing variables and shares policy columns across nodes. [Model card](../docs/MODEL_CARD.md)

## Replication

{_replication(results)}

## Extension

B1 rounds the CG relaxation and re-solves with listings fixed. B2 branches on listings. The nested Phase A check retains its budget and revenue accounting. Small tests verify the zero-radius SAA limit, shelf and radius monotonicity, and agreement with exhaustive assortments.

## Results

{_extension(results)}

{_out_of_sample(results)}

{_penalties(results)}

## Conclusions

DR's median mean regret was lower under the Pareto shift and outside the box. SAA's was lower under generating and correlated demand. The generating law uses an inner box within the paper's support framework. {membership}

## Limitations

The assortment timings cover the sizes that passed the local pilot. Time limits are censored and penalized at twice the cap in PAR2. The port uses HiGHS and Wasserstein ambiguity. The source does not quantify the affine-policy approximation gap. {provenance}

```text
python -m pip install .
python -m pytest -q
python -m src.news_experiments --phase a --jobs 3
python -m src.news_experiments --phase b --jobs 2
python -m src.news_experiments --phase b --jobs 2 --retry-flagged
python -m src.news_oos_runs --jobs 2
python -m src.news_membership
python -m src.news_report
```
"""
    (ROOT / "report" / "report.md").write_text(report, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
