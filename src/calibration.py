"""Run and summarize the paired generator calibration."""

import csv
import json
import os
import platform
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import combinations, product
from pathlib import Path
from statistics import mean

import numpy as np

from .decomposition import RELATIVE_GAP
from .deterministic_equivalent import _solve_scenarios, solve_nominal
from .instance import CAPACITY_COST_SCALE, FIXED_COST_SCALE, budget_scenarios, generate_instance
from .recourse import solve_primal
from .separation import separate
from .solvers import solver_metadata


FACILITIES, CUSTOMERS = 8, 15
SEEDS = tuple(range(20))
BUDGETS = (0, 4)
OPEN_SHARE_TARGET = (0.30, 0.60)
MAX_SHORTAGE_RATE = 0.05
ABS_TOL = 1e-7
REL_TOL = 1e-9
PRICE_INCREASES = (0, 1, 3, 7)
PRICE_SAMPLE_SEED = 550
PRICE_SAMPLE_COUNT = 8192
PRICE_GRID = (0, 1, 1.5, 2.5, 4.5, 6)
PRICE_GRID_FACILITIES = 5
RUN_FIELDS = (
    "seed", "gamma", "fixed_scale", "capacity_scale", "method", "scenarios_in_mip",
    "open_facilities", "open_share", "installed_capacity", "max_demand",
    "max_shortage", "shortage_scenarios", "total_scenarios", "worst_cost_scenario_shortage",
    "fixed_cost", "capacity_cost",
    "worst_recourse_cost", "objective", "lower_bound", "upper_bound", "certificate_gap",
)


def _static_scenarios(instance, gamma, *, expanded=False, grid=False):
    """Select stress scenarios from route costs before solving any design model."""
    def top(scores):
        return tuple(sorted(np.argsort(-scores, kind="stable")[:gamma]))

    selected = {top(instance.dhat), top(instance.dhat * instance.p)}
    for size in range(1, instance.I + 1):
        for facilities in combinations(range(instance.I), size):
            routes = instance.c[list(facilities)]
            for i in range(size):
                prices = routes.copy()
                for increase in PRICE_INCREASES:
                    prices[i] = routes[i] + increase
                    pi = np.minimum(instance.p, prices.min(axis=0))
                    selected.add(top(instance.dhat * pi))

    if expanded:
        # Sample dual prices independently of the design and separation solutions.
        rng = np.random.default_rng(PRICE_SAMPLE_SEED)
        shape = (PRICE_SAMPLE_COUNT, instance.I)
        mu = 5 * rng.random(shape) + rng.choice((0., 0., 0., 15.), (shape[0], 1))
        mu += np.where(rng.random(shape) < rng.uniform(0.1, 0.65, (shape[0], 1)), 40, 0)
        pi = np.minimum(instance.p, (instance.c[None, :, :] + mu[:, :, None]).min(axis=1))
        for scores in instance.dhat * pi:
            selected.add(top(scores))

    if grid:
        # Cover joint increases in the route prices of several open facilities.
        for size in range(2, min(instance.I, PRICE_GRID_FACILITIES) + 1):
            shifts = np.asarray(list(product(PRICE_GRID, repeat=size)))
            shifts = shifts[shifts.min(axis=1) == 0][:, :, None]
            for facilities in combinations(range(instance.I), size):
                routes = instance.c[list(facilities)]
                pi = np.minimum(instance.p, (routes[None, :, :] + shifts).min(axis=1))
                tops = np.argsort(-instance.dhat * pi, axis=1, kind="stable")[:, :gamma]
                selected.update(map(tuple, np.unique(np.sort(tops, axis=1), axis=0)))

    demands = []
    for customers in sorted(selected):
        g = np.zeros(instance.J, dtype=int)
        g[list(customers)] = 1
        demands.append(instance.demand(g))
    return demands


def _check_design(instance, design, gamma):
    """Certify a design against the entire budget with the separation MIP."""
    fixed = float(instance.f @ design.y)
    capacity = float(instance.a @ design.z)
    worst = separate(instance, design.z, gamma)
    primal = solve_primal(instance, design.z, instance.demand(worst.g))
    if not np.isclose(primal.value, worst.value, atol=ABS_TOL, rtol=REL_TOL):
        raise RuntimeError("The separation witness and its primal recourse value disagree")
    upper = fixed + capacity + max(worst.upper_bound, primal.value, worst.value)
    return {
        "fixed_cost": fixed,
        "capacity_cost": capacity,
        "worst_recourse_cost": primal.value,
        "objective": fixed + capacity + primal.value,
        "lower_bound": min(design.lower_bound, design.value),
        "upper_bound": upper,
        "worst_cost_scenario_shortage": float(primal.u.sum()),
    }


def _certified(bounds):
    """Check whether the two-sided objective bounds agree within tolerance."""
    return np.isclose(bounds["upper_bound"], bounds["lower_bound"], atol=ABS_TOL, rtol=REL_TOL)


def _calibrate(seed, gamma):
    """Return a completed calibration row for one seed and budget."""
    instance = generate_instance(FACILITIES, CUSTOMERS, seed)
    if gamma == 0:
        design = solve_nominal(instance)
        method, scenarios = "nominal", 1
    else:
        demands = _static_scenarios(instance, gamma)
        design = _solve_scenarios(instance, demands)
        method, scenarios = "static subset with certificate", len(demands)
    bounds = _check_design(instance, design, gamma)
    if gamma and not _certified(bounds):
        demands = _static_scenarios(instance, gamma, expanded=True)
        design = _solve_scenarios(instance, demands)
        bounds = _check_design(instance, design, gamma)
        method, scenarios = "expanded static subset with certificate", len(demands)
    if gamma and not _certified(bounds):
        demands = _static_scenarios(instance, gamma, expanded=True, grid=True)
        design = _solve_scenarios(instance, demands)
        bounds = _check_design(instance, design, gamma)
        method, scenarios = "route-price grid with certificate", len(demands)
    if not _certified(bounds):
        raise RuntimeError(f"Calibration could not certify seed {seed}, gamma {gamma}: {bounds}")

    # All generated penalties exceed every route cost for their customer.
    # With a complete network, optimal shortage is exactly the aggregate capacity deficit.
    total_capacity = float(design.z.sum())
    scenario_totals = [float(instance.demand(g).sum()) for g in budget_scenarios(instance.J, gamma)]
    max_demand = max(scenario_totals)
    return {
        "seed": seed, "gamma": gamma, "fixed_scale": FIXED_COST_SCALE,
        "capacity_scale": CAPACITY_COST_SCALE, "method": method, "scenarios_in_mip": scenarios,
        "open_facilities": int(design.y.sum()), "open_share": float(design.y.mean()),
        "installed_capacity": total_capacity, "max_demand": max_demand,
        "max_shortage": max(0.0, max_demand - total_capacity),
        "shortage_scenarios": sum(d - total_capacity > ABS_TOL for d in scenario_totals),
        "total_scenarios": len(scenario_totals),
        "certificate_gap": max(0.0, bounds["upper_bound"] - bounds["lower_bound"]), **bounds,
    }


def _metadata():
    """Record solver settings, environment and the complete calibration configuration."""
    return {
        "solver": solver_metadata(),
        "machine": {
            "platform": platform.platform(), "architecture": platform.machine(),
            "processor": platform.processor(), "logical_cpus": os.cpu_count(),
        },
        "python": platform.python_version(),
        "numpy": np.__version__,
        "calibration": {
            "facilities": FACILITIES, "customers": CUSTOMERS, "seeds": SEEDS, "budgets": BUDGETS,
            "fixed_scale": FIXED_COST_SCALE, "capacity_scale": CAPACITY_COST_SCALE,
            "open_share_target": OPEN_SHARE_TARGET, "max_shortage_rate": MAX_SHORTAGE_RATE,
            "stress_price_increases": PRICE_INCREASES,
            "stress_price_sample_seed": PRICE_SAMPLE_SEED, "stress_price_sample_count": PRICE_SAMPLE_COUNT,
            "stress_price_grid": PRICE_GRID, "stress_price_grid_facilities": PRICE_GRID_FACILITIES,
            "absolute_validation_tolerance": ABS_TOL, "relative_validation_tolerance": REL_TOL,
        },
        "decomposition": {"relative_gap": RELATIVE_GAP},
        "pytest": {
            "absolute_tolerance": 1e-7, "relative_tolerance": 1e-9,
            "decomposition_relative_tolerance": 1e-6,
            "decomposition_feasibility_tolerance": 1e-7,
        },
    }


def _completed(path):
    """Read the most recent completed row for each seed and budget at these scales."""
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as file:
        return {
            (int(row["seed"]), int(row["gamma"])): row for row in csv.DictReader(file)
            if row["certificate_gap"] and float(row["fixed_scale"]) == FIXED_COST_SCALE
            and float(row["capacity_scale"]) == CAPACITY_COST_SCALE
        }


def _repair_interrupted_append(path):
    """Discard an incomplete final CSV record left by an interrupted write."""
    if path.exists():
        with path.open("r+b") as file:
            data = file.read()
            if data and not data.endswith(b"\n"):
                file.truncate(data.rfind(b"\n") + 1)


def _append(path, row):
    """Persist a single completed run before moving on to another."""
    write_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=RUN_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerow(row)
        file.flush()
        os.fsync(file.fileno())
    print(f"Calibration complete for seed {row['seed']}, gamma {row['gamma']}", flush=True)


def _summary(path, runs):
    """Calculate every displayed calibration statistic from the run CSV."""
    nominal, robust = [[runs[seed, gamma] for seed in SEEDS] for gamma in BUDGETS]
    groups = nominal, robust

    def average(group, field):
        return mean(float(row[field]) for row in group)

    def count_shortage(group, field):
        return sum(float(row[field]) > ABS_TOL for row in group)

    def count_in_target(group):
        lo, hi = OPEN_SHARE_TARGET
        return sum(lo <= float(row["open_share"]) <= hi for row in group)

    def count_increased():
        return sum(float(b["installed_capacity"]) > float(a["installed_capacity"]) + ABS_TOL
                   for a, b in zip(nominal, robust, strict=True))

    def fraction(n, group):
        return f"{n}/{len(group)}"

    mean_capacity = [average(group, "installed_capacity") for group in groups]
    capacity_increases = count_increased()
    within_target = count_in_target(nominal)
    scenario_counts = [sum(int(row["total_scenarios"]) for row in group) for group in groups]
    shortage_counts = [sum(int(row["shortage_scenarios"]) for row in group) for group in groups]
    shortage_rates = [short / total for short, total in zip(shortage_counts, scenario_counts, strict=True)]
    rows = [
        ("Completed seeds", *(len(group) for group in groups), ""),
        ("Facilities per instance", FACILITIES, FACILITIES, ""),
        ("Customers per instance", CUSTOMERS, CUSTOMERS, ""),
        ("Mean facilities open", *(f"{average(group, 'open_facilities'):.2f}" for group in groups), ""),
        ("Mean opening share", *(f"{average(group, 'open_share'):.1%}" for group in groups), ""),
        (f"Designs in the {OPEN_SHARE_TARGET[0]:.0%} to {OPEN_SHARE_TARGET[1]:.0%} opening range",
         *(fraction(count_in_target(group), group) for group in groups),
         "Pass at nominal demand" if within_target == len(nominal) else "Misses nominal target"),
        ("Mean installed capacity", *(f"{value:.2f}" for value in mean_capacity),
         f"{capacity_increases}/{len(SEEDS)} seeds increased"),
        ("Mean installed capacity change", "", "", f"{mean_capacity[1] - mean_capacity[0]:+.2f}"),
        ("Binary scenarios with shortage", *(f"{n}/{total}" for n, total in zip(shortage_counts, scenario_counts, strict=True)), ""),
        ("Share of binary scenarios with shortage", *(f"{rate:.2%}" for rate in shortage_rates),
         f"{'Pass' if max(shortage_rates) <= MAX_SHORTAGE_RATE else 'Misses target'} (limit {MAX_SHORTAGE_RATE:.0%})"),
        ("Designs with shortage in any scenario",
         *(fraction(count_shortage(group, "max_shortage"), group) for group in groups), ""),
        ("Designs with shortage in the returned worst-cost scenario",
         *(fraction(count_shortage(group, "worst_cost_scenario_shortage"), group) for group in groups), ""),
        ("Largest shortage in any scenario",
         *(f"{max(float(row['max_shortage']) for row in group):.2f}" for group in groups), ""),
        ("Largest optimality certificate gap",
         *(f"{max(float(row['certificate_gap']) for row in group):.2e}" for group in groups), ""),
        ("Mean fixed cost", *(f"{average(group, 'fixed_cost'):.2f}" for group in groups), ""),
        ("Mean capacity cost", *(f"{average(group, 'capacity_cost'):.2f}" for group in groups), ""),
        ("Mean worst-case recourse cost", *(f"{average(group, 'worst_recourse_cost'):.2f}" for group in groups), ""),
        ("Fixed-cost coefficient", *(group[0]["fixed_scale"] for group in groups), ""),
        ("Capacity-cost coefficient", *(group[0]["capacity_scale"] for group in groups), ""),
    ]
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("metric", "gamma_0", "gamma_4", "paired_check"))
        writer.writerows(rows)


def run_calibration(results_dir: Path, jobs: int = 1) -> None:
    """Resume the paired calibration and write its run data and summary."""
    results_dir.mkdir(parents=True, exist_ok=True)
    meta_path = results_dir / "meta.json"
    metadata = _metadata()
    path = results_dir / "calibration_runs.csv"
    saved = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    if path.exists() and any(saved.get(key) != value for key, value in json.loads(json.dumps(metadata)).items()):
        raise ValueError("Calibration provenance differs. Choose a new results directory.")
    if not path.exists():
        meta_path.write_text(json.dumps({**saved, **metadata}, indent=2) + "\n", encoding="utf-8")
    _repair_interrupted_append(path)
    complete = _completed(path)
    pending = [(seed, gamma) for seed in SEEDS for gamma in BUDGETS if (seed, gamma) not in complete]
    if jobs == 1:
        for run in pending:
            _append(path, _calibrate(*run))
    elif pending:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            tasks = [pool.submit(_calibrate, *run) for run in pending]
            for task in as_completed(tasks):
                _append(path, task.result())
    _summary(results_dir / "calibration_summary.csv", _completed(path))
