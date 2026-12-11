"""Write the newsvendor report from available experiment CSVs."""

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import median

from .experiment_summary import _read
from .news_experiments import ROOT, _effective


def _fraction(values, predicate):
    return f"{sum(predicate(value) for value in values)}/{len(values)}"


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
    tables = ["| Items × samples | Direct median s | CG median s | Benders median s | CG pricing share |",
              "|---|---:|---:|---:|---:|"]
    for size in sorted({key[0] for key in groups}):
        group = [pack for (dimension, seed), pack in groups.items() if dimension == size]
        medians = [[float(x[method]["time"]) for x in group if method in x]
                   for method in ("direct", "cg", "benders")]
        shares = [float(x["cg"]["pricing_share"]) for x in group if "cg" in x]
        cells = [f"{median(values):.2f}" if values else "—" for values in medians]
        tables.append(f"| {size} | " + " | ".join(cells) + f" | {median(shares):.1%} |" if shares else
                      f"| {size} | " + " | ".join(cells) + " | — |")
    direct_pairs = [float(r["paired_speedup"]) for r in paired if r["method"] == "cg" and r["paired_speedup"]]
    benders_pairs = [float(group["benders"]["time"]) / float(group["cg"]["time"])
                     for group in groups.values() if "benders" in group and "cg" in group]
    pilot = _read(results / "news_size_decisions_a.csv")
    dropped = [f"{r['n']}×{r['N']}" for r in pilot if r["decision"] == "drop"]
    scope = f"The pilot dropped {', '.join(dropped)}. " if dropped else ""
    return (f"CG and the direct LP agreed on {len(matched)}/{len(checks)} tested instances. The largest relative "
            f"difference was {difference:.2g}. CG was faster than the direct LP in {_fraction(direct_pairs, lambda x: x > 1)} "
            f"paired solves and faster than Benders in {_fraction(benders_pairs, lambda x: x > 1)}. {scope}"
            "Timing evidence concerns the retained archive prefixes. [Acceptance](../results/replication_acceptance.csv) "
            "[Paired comparisons](../results/paired_replication.csv)\n\n" + "\n".join(tables))


def _extension(results):
    rows = list(_effective(_read(results / "assortment.csv")).values())
    if not rows:
        return "The assortment grid has no finished measurements."
    group = defaultdict(list)
    for row in rows:
        group[row["size"], row["method"]].append(row)
    table = ["| Items × samples | Method | Finished / logged | Median finished s | PAR2 s | Pricing share |",
             "|---|---|---:|---:|---:|---:|"]
    for (size, method), items in sorted(group.items()):
        done = [float(r["time"]) for r in items if r["status"] in {"optimal", "heuristic"}]
        costs = done + [2*float(r["limit"]) for r in items if r["status"] == "time_limit"]
        share = [float(r["pricing_share"]) for r in items if r["status"] in {"optimal", "heuristic", "time_limit"}]
        elapsed = f"{median(done):.2f}" if done else "—"
        par2 = f"{sum(costs)/len(costs):.2f}" if costs else "—"
        price = f"{median(share):.1%}" if share else "—"
        table.append(f"| {size} | {method} | {len(done)}/{len(items)} | {elapsed} | {par2} | {price} |")
    paired = _read(results / "paired_assortment.csv")
    b2 = [float(r["paired_speedup"]) for r in paired if r["method"]=="B2" and r["paired_speedup"]]
    b1_regret = [float(r["objective_regret"]) for r in paired if r["method"]=="B1" and r["objective_regret"]]
    sensitivity = _read(results / "news_penalty_sensitivity.csv")
    scope = f" The penalty slice contains {len(sensitivity)} additional measurements." if sensitivity else ""
    return (f"B2 beat B0 in {_fraction(b2, lambda x: x > 1)} paired finishes. "
            f"B1 returned a higher DR cost in {_fraction(b1_regret, lambda x: x > 1e-6)} comparable cases.{scope} "
            "The per-seed file identifies the winning radius and shelf settings and retains both timeouts and gaps. "
            "[Paired assortment results](../results/paired_assortment.csv) [Pilot decisions](../results/news_size_decisions_b.csv)\n\n"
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
    lines = ["| Sampler | Paired cases | Median DR minus SAA mean profit | Median mean regret DR / SAA / mean |",
             "|---|---:|---:|---:|"]
    for sampler, items in sorted(data.items()):
        advantage = median(float(r["DR"]["mean_profit"]) - float(r["SAA"]["mean_profit"]) for r in items)
        regret = " / ".join(f"{median(float(r[name]['mean_regret']) for r in items):.2f}" for name in ("DR", "SAA", "mean"))
        lines.append(f"| {sampler} | {len(items)} | {advantage:+.2f} | {regret} |")
    return ("Regret uses the best realized profit of the three fixed designs on each paired draw. The linked ledger "
            "includes tail profit, stockout, spoilage, cost components and ambiguity membership diagnostics. "
            "[Hold-out results](../results/news_oos.csv)\n\n" + "\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    results = args.results_dir
    report = f"""# Distributionally robust newsvendor assortment

## Model

The Phase A model orders before demand and protects expected sales under an event-wise Wasserstein ambiguity set. The order vector has the paper's purchase-budget equality. Affine leftover policies give the sparse LP. Column generation prices missing policy coefficients, uses strategic column selection, and checks KKT feasibility at stalls. Phase B adds listing binaries and a common shelf constraint, charges purchase and shortage costs, and uses zero salvage. Branch-and-price fixes first-stage listing variables and shares policy columns across nodes. [Model card](../docs/MODEL_CARD.md)

## Replication

{_replication(results)}

## Extension

The monolithic model is the reference for cost regret. B1 rounds the CG relaxation and re-solves with its listings fixed. B2 branches on the listings. The nested Phase A check retains the original budget and revenue accounting. Small tests verify the SAA limit, shelf and radius monotonicity, and the optimum against exhaustive assortments.

## Results

{_extension(results)}

{_out_of_sample(results)}

## Conclusions

The paired results identify the instances where decomposition helped. Finished-run medians describe completed runs and PAR2 incorporates time limits. Pricing shares are measured for each solver call, including event subproblems and KKT checks. Hold-out comparisons use common draws across designs.

## Limitations

The port uses HiGHS and Wasserstein ambiguity. The paper's other ambiguity model is documented in the model card. The source gives no numerical bound on the loss from restricting policies to the affine class, so that gap is unquantified here. The timing comparison is specific to these data, solver settings and hardware.

```text
python -m pip install .
python -m pytest -q
python -m src.news_experiments --phase all --jobs 3
python -m src.news_oos_runs --jobs 3
python -m src.news_report
```
"""
    (ROOT / "report" / "report.md").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
