"""Generate the report figures from experiment CSVs and a saved bounds trace."""

import argparse
from dataclasses import asdict
from pathlib import Path
from statistics import median

from .experiment_summary import E2_KEY, _overlay, _read, _write
from .experiments import DECOMPOSITIONS, TIME_LIMIT, _awake_during_measurement
from .instance import generate_instance


TRACE_FIELDS = [
    "I", "J", "gamma", "seed", "algorithm", "status", "time_limit", "iteration",
    "lb", "ub", "master_time", "separation_time", "master_rows", "master_cols",
]
METHOD_NAMES = {"benders": "Benders", "ccg": "C&CG"}
BLUE = "#17629C"
ORANGE = "#B45119"
SLATE = "#525D68"


def _representative(results: Path) -> tuple[int, int, int, int]:
    """Use the seed closest to the C&CG median on a jointly converged middle-size case."""
    rows = _overlay(_read(results / "e2_runs.csv"), _read(results / "e2_timing_retries.csv"), E2_KEY)
    size_budget = (8, 15, 4)
    paired = {}
    for row in rows:
        if tuple(int(row[field]) for field in ("I", "J", "gamma")) == size_budget:
            paired.setdefault(int(row["seed"]), {})[row["algorithm"]] = row
    ccg_times = {
        seed: float(methods["ccg"]["total_time"]) for seed, methods in paired.items()
        if all(methods.get(method, {}).get("status") == "converged" for method in DECOMPOSITIONS)
    }
    if not ccg_times:
        raise ValueError("The representative E2 group has no jointly converged seeds")
    middle = median(ccg_times.values())
    seed = min(ccg_times, key=lambda candidate: (abs(ccg_times[candidate] - middle), candidate))
    return (*size_budget, seed)


def _capture_trace(results: Path) -> list[dict]:
    """Save each method's completed trace before solving with the other method."""
    path = results / "report_convergence.csv"
    rows = _read(path)
    I, J, gamma, seed = _representative(results)
    case = dict(I=I, J=J, gamma=gamma, seed=seed)
    selected = [row for row in rows if all(int(row[field]) == value for field, value in case.items())]
    done = {row["algorithm"] for row in selected}
    if done == DECOMPOSITIONS.keys():
        return selected

    instance = generate_instance(I, J, seed)
    with _awake_during_measurement():
        for algorithm, solve in DECOMPOSITIONS.items():
            if algorithm in done:
                continue
            print(f"Capturing {algorithm} bounds for ({I}, {J}), Gamma {gamma}, seed {seed}", flush=True)
            solution = solve(instance, gamma, time_limit=TIME_LIMIT)
            if not solution.history:
                raise RuntimeError(f"{algorithm} returned no iteration bounds")
            captured = [{**case, "algorithm": algorithm, "status": solution.status,
                         "time_limit": TIME_LIMIT, **asdict(entry)} for entry in solution.history]
            rows.extend(captured)
            selected.extend(captured)
            _write(path, TRACE_FIELDS, rows)
            print(f"Saved {len(captured)} {algorithm} iterations ({solution.status})", flush=True)
    return selected


def _figure_footer(fig, xlabel: str, handles, labels=None) -> None:
    """Reserve independent space for the common axis label and legend."""
    fig.get_layout_engine().set(rect=(0.0, 0.16, 1.0, 0.84))
    fig.supxlabel(xlabel, y=0.095)
    fig.legend(handles=handles, labels=labels, loc="lower center", bbox_to_anchor=(0.5, 0.0),
               ncols=len(handles), frameon=False)


def _runtime_figure(plt, results: Path, output: Path, time_limit: float) -> None:
    """Plot complete E2 groups with seed ranges and visibly censored measurements."""
    from matplotlib.lines import Line2D
    from matplotlib.ticker import FuncFormatter

    complete = [row for row in _read(results / "summary_e2.csv")
                if int(row["completed_runs"]) == int(row["expected_seeds"])]
    sizes = sorted({(int(row["I"]), int(row["J"])) for row in complete})
    if not sizes:
        raise ValueError("No complete E2 groups to plot")
    fig, grid = plt.subplots(1, len(sizes), figsize=(7.6, 3.05), sharey=True,
                             squeeze=False, layout="constrained")
    handles = []
    for ax, (I, J) in zip(grid[0], sizes, strict=True):
        rows = [row for row in complete if (int(row["I"]), int(row["J"])) == (I, J)]
        for (method, name), color, marker in zip(METHOD_NAMES.items(), (ORANGE, BLUE), ("o", "s"), strict=True):
            data = sorted((row for row in rows if row["algorithm"] == method), key=lambda row: int(row["gamma"]))
            gamma = [int(row["gamma"]) for row in data]
            centers = [float(row["total_time_median"]) for row in data]
            lower = [float(row["total_time_min"]) for row in data]
            upper = [float(row["total_time_max"]) for row in data]
            ax.errorbar(gamma, centers,
                        yerr=[[center - lo for center, lo in zip(centers, lower, strict=True)],
                              [hi - center for center, hi in zip(centers, upper, strict=True)]],
                        color=color, marker=marker, capsize=3, linewidth=1.5, markersize=4)
            for x, y, row in zip(gamma, upper, data, strict=True):
                if int(row["time_limited_runs"]):
                    ax.scatter(x, y, color=color, marker="x", zorder=5, s=35)
            if ax is grid[0, 0]:
                handles.append(Line2D([], [], color=color, marker=marker, label=name))

        ax.axhline(time_limit, color=SLATE, linestyle=":", linewidth=1)
        ax.set(title=f"({I}, {J})", yscale="log", xticks=sorted({int(row["gamma"]) for row in rows}))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
        ax.grid(axis="y", alpha=0.25)

    grid[0, 0].set_ylabel("Elapsed time (s, log scale)")
    handles.extend([Line2D([], [], color=SLATE, linestyle=":", label="Time limit"),
                    Line2D([], [], color=SLATE, marker="x", linestyle="none", label="Timeout in group")])
    _figure_footer(fig, r"Demand budget $\Gamma$", handles)
    fig.savefig(output / "runtime.png", dpi=220)
    plt.close(fig)


def _convergence_figure(plt, trace: list[dict], output: Path) -> None:
    """Compare both methods' certified bounds on the selected instance."""
    from matplotlib.ticker import MaxNLocator, StrMethodFormatter

    fig, axes = plt.subplots(1, len(METHOD_NAMES), figsize=(7.6, 3.0), sharey=True, layout="constrained")
    for ax, (method, name) in zip(axes, METHOD_NAMES.items(), strict=True):
        rows = sorted((row for row in trace if row["algorithm"] == method), key=lambda row: int(row["iteration"]))
        iterations = [int(row["iteration"]) for row in rows]
        lower = [float(row["lb"]) for row in rows]
        upper = [float(row["ub"]) for row in rows]
        ax.fill_between(iterations, lower, upper, step="post", color=BLUE, alpha=0.08)
        ax.step(iterations, lower, where="post", color=BLUE, label="Lower bound")
        ax.step(iterations, upper, where="post", color=ORANGE, linestyle="--", label="Upper bound")
        ax.scatter(iterations[-1], lower[-1], color=BLUE, s=18, zorder=5)
        ax.scatter(iterations[-1], upper[-1], color=ORANGE, s=18, zorder=5)
        ax.set(title=name, ylim=(0, None))
        ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=6))
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
        ax.grid(axis="y", alpha=0.25)
    axes[0].set_ylabel("Objective bound")
    handles, labels = axes[0].get_legend_handles_labels()
    _figure_footer(fig, "Iteration", handles, labels)
    fig.savefig(output / "convergence.png", dpi=220)
    plt.close(fig)


def _robustness_figure(plt, results: Path, output: Path) -> None:
    """Contrast median seed-level mean and tail costs on both sampled demand sets."""
    from matplotlib.lines import Line2D
    from matplotlib.ticker import StrMethodFormatter

    samples = {"uniform": "Uniform demand", "stress": "Stress demand"}
    rows = [row for row in _read(results / "summary_e3.csv") if row["evaluation"] in samples]
    sizes = sorted({(int(row["I"]), int(row["J"])) for row in rows})
    if not sizes:
        raise ValueError("No E3 sampled evaluations to plot")
    fig, axes = plt.subplots(len(sizes), len(samples), figsize=(7.6, 4.65), sharey=True,
                             squeeze=False, layout="constrained")
    metrics = {"mean_total_cost_median": ("Mean", BLUE, "o"),
               "p95_total_cost_median": ("95th percentile", ORANGE, "s")}
    for grid, (I, J) in zip(axes, sizes, strict=True):
        for ax, (evaluation, label) in zip(grid, samples.items(), strict=True):
            selected = sorted((row for row in rows if row["evaluation"] == evaluation
                               and (int(row["I"]), int(row["J"])) == (I, J)),
                              key=lambda row: int(row["gamma_design"]))
            budgets = [int(row["gamma_design"]) for row in selected]
            ticks = [f"{budget}*" if int(row["time_limited_designs"]) else str(budget)
                     for budget, row in zip(budgets, selected, strict=True)]
            for field, (_, color, marker) in metrics.items():
                values = [float(row[field]) for row in selected]
                ax.plot(budgets, values, color=color, marker=marker, linewidth=1.5, markersize=4)
            ax.set(title=f"{label} · ({I}, {J})", xticks=budgets, xticklabels=ticks)
            ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
            ax.grid(axis="y", alpha=0.25)

    fig.supylabel("Total cost (median across seeds)")
    handles = [Line2D([], [], color=color, marker=marker, label=label) for label, color, marker in metrics.values()]
    handles.append(Line2D([], [], linestyle="none", label="* Includes a time-limit design"))
    _figure_footer(fig, r"Design budget $\Gamma_{\rm design}$", handles)
    fig.savefig(output / "robustness.png", dpi=220)
    plt.close(fig)


def _plot_figures(results: Path, trace: list[dict]) -> None:
    """Render the saved data without GUI dependencies."""
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    output = results / "figures"
    output.mkdir(exist_ok=True)
    with plt.rc_context({"font.size": 9, "axes.titlesize": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": "#89929B",
                         "axes.labelcolor": "#1F2830", "text.color": "#1F2830"}):
        _runtime_figure(plt, results, output, float(trace[0]["time_limit"]))
        _convergence_figure(plt, trace, output)
        _robustness_figure(plt, results, output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    parser.add_argument("--trace-only", action="store_true", help="save bounds without drawing figures")
    args = parser.parse_args()
    trace = _capture_trace(args.results_dir)
    if not args.trace_only:
        _plot_figures(args.results_dir, trace)


if __name__ == "__main__":
    main()
