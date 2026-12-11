"""Build the Markdown report and, when available, export it with Pandoc."""

import argparse
import csv
import os
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from . import instance
from .decomposition import RELATIVE_GAP
from .experiment_summary import E2_KEY, _overlay, _read
from .experiments import TIME_LIMIT
from .report_figures import _representative


ROOT = Path(__file__).resolve().parents[1]
MODEL = r"""## Problem and algorithms

We study a variant of the Zeng and Zhao location-transportation problem. Adding a shortage penalty gives feasible recourse for every design and demand. The numerical results are **not comparable to those of the original paper**. [Zeng and Zhao, *Solving two-stage robust optimization problems using a column-and-constraint generation method*](https://doi.org/10.1016/j.orl.2013.05.003)

Open facilities with $y_i\in\{0,1\}$ and install $0\le z_i\le K_i y_i$. For integer $\Gamma$, demand is $d=\bar d+\hat d\odot g$, with $g\in G_\Gamma=\{g\in[0,1]^J:\sum_j g_j\le\Gamma\}$. The objective is $\min_{y,z}\{f^\top y+a^\top z+\max_{g\in G_\Gamma}Q(z,d)\}$, where

$$
\begin{aligned}
Q(z,d)&=\min_{x,u\ge0}\left\{\sum_{ij}c_{ij}x_{ij}+p^\top u:\ \sum_j x_{ij}\le z_i,\quad \sum_i x_{ij}+u_j\ge d_j\right\}\\
&=\max_{\mu\ge0,\,0\le\pi\le p}\left\{d^\top\pi-z^\top\mu:\ \pi_j-\mu_i\le c_{ij}\right\}.
\end{aligned}
$$

Both algorithms minimize $f^\top y+a^\top z+\eta$ in the master. Its best bound gives a lower bound. Evaluating a design with the shared separation MIP gives an upper bound. Separation maximizes dual recourse over binary budget vertices and uses $p_j$ to linearize $g_j\pi_j$.

**Single-cut Benders.** Start with $\eta\ge0$. At an incumbent, solve separation and add $\eta\ge(d^k)^\top\pi^k-\sum_i\mu_i^k z_i$. A previously seen demand can yield a distinct cut.

**C&CG.** Start with the nominal scenario. Add a shipment and shortage block for each new worst-case demand and constrain $\eta$ to dominate its recourse cost. A repeated scenario certifies convergence.
"""


def _parameters(results: Path) -> dict[str, str]:
    """Export generator and solve constants before they appear in the report."""
    calibration = {row["metric"]: row for row in _read(results / "calibration_summary.csv")}
    settings = {
        "coordinate_lower": instance.COORDINATE_BOUNDS[0],
        "coordinate_upper": instance.COORDINATE_BOUNDS[1],
        "coordinate_dimension": instance.COORDINATE_DIMENSIONS,
        "distance_scale": instance.DISTANCE_SCALE,
        "nominal_demand_lower": instance.NOMINAL_DEMAND_BOUNDS[0],
        "nominal_demand_upper": instance.NOMINAL_DEMAND_BOUNDS[1],
        "deviation_scale": instance.DEMAND_DEVIATION_SCALE,
        "facility_limit_lower": instance.FACILITY_LIMIT_BOUNDS[0],
        "facility_limit_upper": instance.FACILITY_LIMIT_BOUNDS[1],
        "penalty_scale": instance.SHORTAGE_PENALTY_SCALE,
        "fixed_cost_scale": calibration["Fixed-cost coefficient"]["gamma_0"],
        "capacity_cost_scale": calibration["Capacity-cost coefficient"]["gamma_0"],
        "decomposition_relative_gap": RELATIVE_GAP,
        "wall_limit_seconds": int(TIME_LIMIT),
    }
    path = results / "report_parameters.csv"
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("parameter", "value"))
        writer.writerows(settings.items())
    return {row["parameter"]: row["value"] for row in _read(path)}


def _range(row: dict, field: str, decimals: int) -> str:
    median, low, high = (float(row[f"{field}_{stat}"]) for stat in ("median", "min", "max"))
    return f"{median:.{decimals}f} [{low:.{decimals}f}-{high:.{decimals}f}]"


def _e2_table(results: Path) -> tuple[str, str]:
    groups = defaultdict(dict)
    for row in _read(results / "summary_e2.csv"):
        if row["completed_runs"] == row["expected_seeds"]:
            key = tuple(int(row[field]) for field in ("I", "J", "gamma"))
            groups[key][row["algorithm"]] = row
    lines = ["| Size | $\\Gamma$ | Benders s | Benders it. | C&CG s | C&CG it. |",
             "|--------|------:|-------------------------:|--------------:|-------------------------:|-------------:|"]
    quicker = fewer = 0
    for (I, J, gamma), group in sorted(groups.items()):
        b, c = group["benders"], group["ccg"]
        quicker += float(c["total_time_median"]) < float(b["total_time_median"])
        fewer += float(c["iterations_median"]) < float(b["iterations_median"])
        cells = [f"{I}×{J}", str(gamma)]
        for row in (b, c):
            capped = " †" if int(row["time_limited_runs"]) else ""
            cells.extend((_range(row, "total_time", 1) + capped, _range(row, "iterations", 0)))
        lines.append("| " + " | ".join(cells) + " |")
    result = f"C&CG had lower median wall time in {quicker}/{len(groups)} groups and fewer median iterations in {fewer}/{len(groups)}."
    return "\n".join(lines), result


def _e3_table(results: Path) -> str:
    groups = defaultdict(dict)
    for row in _read(results / "summary_e3.csv"):
        key = tuple(int(row[field]) for field in ("I", "J", "gamma_design"))
        groups[key][row["evaluation"], row["gamma_eval"]] = row
    lines = ["| Size | $\\Gamma_d$ | Nominal | Worst | Uniform M / SD / P95 | Stress M / SD / P95 | Short U / S |",
             "|-------|-----:|---------:|---------:|-------------------------:|-------------------------:|------------------:|"]

    def cost(row, field="mean_total_cost"):
        return f"{float(row[f'{field}_median']):,.0f}"

    for (I, J, gamma), group in sorted(groups.items()):
        nominal = group["nominal", ""]
        uniform, stress = group["uniform", ""], group["stress", ""]
        worst = group["worst_case", str(max(int(b) for (kind, b) in group if kind == "worst_case"))]
        cells = [f"{I}×{J}", str(gamma), cost(nominal), cost(worst)]
        for row in (uniform, stress):
            cells.append(" / ".join(cost(row, field) for field in ("mean_total_cost", "std_total_cost", "p95_total_cost")))
        cells.append(" / ".join(f"{float(row['shortage_frequency_median']):.2%}".replace(".00%", "%")
                                for row in (uniform, stress)))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _paired_comparison(results: Path) -> str:
    pairs = defaultdict(dict)
    for row in _overlay(_read(results / "e2_runs.csv"), _read(results / "e2_timing_retries.csv"), E2_KEY):
        if row["status"] == "converged":
            key = tuple(row[field] for field in ("I", "J", "gamma", "seed"))
            pairs[key][row["algorithm"]] = float(row["total_time"])
    wins = [(key, pair) for key, pair in pairs.items() if pair.get("benders", float("inf")) < pair.get("ccg", -1)]
    if not wins:
        return "C&CG was at least as fast in every jointly converged pair."
    examples = [f"{I}×{J}, $\\Gamma={g}$, seed {seed} ({pair['benders']:.2f} vs. {pair['ccg']:.2f} s)"
                for (I, J, g, seed), pair in wins]
    return "Benders was faster at " + ", and at ".join(examples) + "."


def _write_report(results: Path, destination: Path) -> None:
    p = _parameters(results)
    e1, = (row for row in _read(results / "summary_e1.csv") if row["gamma"] == "all")
    e1_runs = _read(results / "e1_runs.csv")
    seed_values = [int(row["seed"]) for row in e1_runs]
    budgets = ",".join(str(g) for g in sorted({int(row["gamma"]) for row in e1_runs}))
    calibration_seeds = [int(row["seed"]) for row in _read(results / "calibration_runs.csv")]
    calibration = {row["metric"]: row["gamma_0"] for row in _read(results / "calibration_summary.csv")}
    pilot, = _read(results / "e2_size_decision.csv")
    e2, e2_result = _e2_table(results)
    I, J, gamma, seed = _representative(results)
    trace_rows = [r for r in _read(results / "report_convergence.csv")
                  if tuple(int(r[key]) for key in ("I", "J", "gamma", "seed")) == (I, J, gamma, seed)]
    trace_iterations = {method: max(int(r["iteration"]) for r in trace_rows if r["algorithm"] == method)
                        for method in ("benders", "ccg")}
    evaluation_rows = _read(results / "summary_e3.csv")
    draws = int(float(next(row["sample_count_median"] for row in evaluation_rows if row["evaluation"] == "uniform")))
    unfinished_designs = sum(int(r["time_limited_designs"]) for r in evaluation_rows if r["evaluation"] == "nominal")
    total_designs = sum(int(r["expected_seeds"]) for r in evaluation_rows if r["evaluation"] == "nominal")
    reported_gap = f"{float(p['decomposition_relative_gap']):.0e}"
    settings = (
        f"Coordinates are uniform on $[{p['coordinate_lower']},{p['coordinate_upper']}]^{p['coordinate_dimension']}$ and $c_{{ij}}$ is "
        f"{p['distance_scale']} times Euclidean distance. Nominal demands are discrete uniform from "
        f"{p['nominal_demand_lower']} through {p['nominal_demand_upper']}. Use $\\hat d_j={p['deviation_scale']}\\bar d_j$, "
        f"$K_i\\sim U[{p['facility_limit_lower']},{p['facility_limit_upper']}]\\,D$ and $p_j={p['penalty_scale']}\\max_i c_{{ij}}$, "
        f"with $D=\\sum_j\\bar d_j$. The calibrated costs are $f_i={float(p['fixed_cost_scale']):.2f}\\bar cD/I$ and "
        f"$a_i={float(p['capacity_cost_scale']):.2f}\\bar c$, where $\\bar c$ is the mean route cost. "
        f"Calibration used seeds {min(calibration_seeds)}-{max(calibration_seeds)} and nominal designs opened "
        f"{calibration['Mean opening share']} of facilities on average. Experiments used seeds {min(seed_values)}-{max(seed_values)}. "
        "[Settings](../results/report_parameters.csv) and [calibration](../results/calibration_summary.csv)"
    )
    pilot_note = ""
    if pilot["decision"] == "dropped_after_time_limit":
        pilot_note = (f" Both {pilot['I']}×{pilot['J']} pilots at $\\Gamma={pilot['pilot_gamma']}$ timed out, so the remaining cases at that size were dropped.")
    retry_count = len(_read(results / "e2_timing_retries.csv"))
    timing_note = (f" The summaries use same-limit reruns for {retry_count} standby-affected measurements."
                   if retry_count else "")
    destination.write_text(
        "# Budgeted robust location and transportation\n\n" + MODEL + f"""
## Instances

{settings}

## Results

**E1 correctness.** At {e1_runs[0]['I']}×{e1_runs[0]['J']} and $\\Gamma\\in\\{{{budgets}\\}}$, both methods agreed with the deterministic equivalent on all {e1['instances_all_converged']} cases. The maximum relative differences were {float(e1['benders_vs_de_max_relative_difference']):.2e} for Benders and {float(e1['ccg_vs_de_max_relative_difference']):.2e} for C&CG. [E1 summary](../results/summary_e1.csv)

**E2 algorithm comparison.** Wall seconds and iterations are medians [min-max] over seeds. The relative gap tolerance was `{reported_gap}` and the cap was {p['wall_limit_seconds']} s. A dagger marks groups containing time-limited runs, whose observed times and iterations are included.{pilot_note}{timing_note} [E2 summary](../results/summary_e2.csv)

{e2}

\\clearpage

**E3 value of robustness.** The table reports seed medians of total cost and shortage frequency. Mean (M), standard deviation (SD) and P95 summarize {draws:,} paired draws per sampler and seed. Uniform draws perturb each customer independently. Stress draws put full deviations on a random quarter-budget subset. Worst cost uses the largest evaluation budget for each size. Time-limit incumbents account for {unfinished_designs}/{total_designs} designs. [E3 summary](../results/summary_e3.csv)

{_e3_table(results)}

## Conclusions

{e2_result} {_paired_comparison(results)} The observed win was narrow. At the higher budgets of the largest retained size, Benders frequently hit the cap. The largest pilot yielded no certified comparison.

Half-budget designs pay more at nominal demand and incur lower mean and tail costs under uniform perturbations. Quarter-budget designs achieve the lowest stress mean and tail costs at both sizes. Shortage falls sharply with larger design budgets under uniform sampling, which can generate demand outside the chosen budget. The penalty still permits shortage in worst-cost scenarios. The optional stochastic baseline was omitted.

## Limitations

The study uses small instances from one generator and HiGHS in place of a commercial solver. It uses neither branch-and-Benders-cut nor tuned cut strategies. The timing comparison applies to this instance family and solver configuration.

## Next steps

Test scenario reduction inside C&CG as proposed in Prompt 5. Retain the full separation oracle to certify the final design and measure the effect on master size and wall time.

**Reproduce from the repository root**

```text
python -m pip install .
python -m src.report --reproduce
```

The command resumes existing CSVs. A fresh checkout with an empty `results/` reruns the study and regenerates the figures. Pandoc with XeLaTeX also exports the PDF.

\\clearpage

## Figures

![Runtime vs. demand budget. Points are seed medians and whiskers show the observed minimum and maximum. A cross marks a group containing a time limit.](../results/figures/runtime.png){{width=95%}}

![Lower and upper bounds by iteration for {I}×{J}, budget {gamma}, seed {seed}, closest to the median C&CG runtime in this group. In the rerun, Benders took {trace_iterations['benders']} iterations and C&CG took {trace_iterations['ccg']}.](../results/figures/convergence.png){{width=95%}}

\\clearpage

![Sample mean and 95th-percentile total cost by design budget. Each point is the median across seeds of the indicated sample statistic.](../results/figures/robustness.png){{width=95%}}
""", encoding="utf-8",
    )


def _pandoc() -> str | None:
    command = shutil.which("pandoc")
    if command:
        return command
    bundled = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "RStudio/resources/app/bin/quarto/bin/tools/pandoc.exe"
    return str(bundled) if os.name == "nt" and bundled.is_file() else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reproduce", action="store_true", help="run or resume calibration and experiments first")
    args = parser.parse_args()
    if args.reproduce:
        for module, flags in (("src.validation", ("--jobs", "3")), ("src.experiments", ("--jobs", "6")),
                              ("src.experiment_recovery", ())):
            subprocess.run([sys.executable, "-m", module, *flags], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-m", "src.report_figures"], cwd=ROOT, check=True)
    report_dir = ROOT / "report"
    report_dir.mkdir(exist_ok=True)
    _write_report(ROOT / "results", report_dir / "location_transportation.md")
    if pandoc := _pandoc():
        subprocess.run([pandoc, "location_transportation.md", "--pdf-engine=xelatex", "-V", "geometry:a4paper,margin=15mm",
                        "-V", "fontsize=10pt", "-V", "colorlinks=true", "-o", "location_transportation.pdf"], cwd=report_dir, check=True)


if __name__ == "__main__":
    main()
