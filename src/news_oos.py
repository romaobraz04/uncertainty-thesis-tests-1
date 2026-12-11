"""Paired demand simulation, ambiguity-set diagnostics, and decision regret."""

from dataclasses import dataclass

import numpy as np


OOS_DRAWS = 10_000
TAIL_FRACTION = 0.05
TRAINING_BOX_FRACTION = 0.90
COMMON_DEMAND_PROBABILITY = 0.65
SHIFT_BOUNDS = (0.25, 0.95)
PARETO_SHAPE = 2.5
PARETO_MIN_FRACTION = 0.45
OUTSIDE_BOUNDS = (1.05, 1.35)
SEED_NAMESPACE = 41863
MEMBERSHIP_TOLERANCE = 1e-9
DISTANCE_BATCH = 128
SAMPLERS = ("generating", "correlated", "mean_shift", "shifted_pareto", "outside_box")
OOS_SETTINGS = {
    "draws": OOS_DRAWS,
    "tail_fraction": TAIL_FRACTION,
    "training_box_fraction": TRAINING_BOX_FRACTION,
    "correlated_common_uniform_probability": COMMON_DEMAND_PROBABILITY,
    "mean_shift_fractions": SHIFT_BOUNDS,
    "shifted_pareto_shape": PARETO_SHAPE,
    "shifted_pareto_min_fraction": PARETO_MIN_FRACTION,
    "outside_box_fractions": OUTSIDE_BOUNDS,
    "seed_namespace": SEED_NAMESPACE,
    "membership_tolerance": MEMBERSHIP_TOLERANCE,
    "samplers": SAMPLERS,
    "profit_std_ddof": 0,
    "stockout_rate": "fraction of draw-item pairs with unmet demand across all items",
    "spoilage_rate": "expected unsold units divided by ordered units, zero if no orders",
    "regret_reference": "largest realized profit among the supplied designs on the same draw",
    "leftover_cost": "foregone sales revenue for unused inventory at zero salvage",
    "membership_scope": "exact support exclusions and lower/upper certificates for each empirical test distribution",
}


@dataclass(frozen=True)
class DemandEvaluationSample:
    """One fixed test stream and certificates independent of the design."""

    name: str
    demands: np.ndarray
    box_support: str
    empirical_outside_box: float
    wasserstein_lower_bound: float | None
    wasserstein_upper_bound: float | None
    saa_membership: str
    deterministic_membership: str


def _draws(sampler, rng, upper):
    """Sample a demand law whose support differs from the model ambiguity support."""
    shape = (OOS_DRAWS, len(upper))
    if sampler == "generating":
        demand = rng.uniform(0, TRAINING_BOX_FRACTION, size=shape)
    elif sampler == "correlated":
        use_common = rng.random((OOS_DRAWS, 1)) < COMMON_DEMAND_PROBABILITY
        common = rng.random((OOS_DRAWS, 1))
        demand = np.where(use_common, common, rng.random(shape)) * TRAINING_BOX_FRACTION
    elif sampler == "mean_shift":
        demand = rng.uniform(*SHIFT_BOUNDS, size=shape)
    elif sampler == "shifted_pareto":
        demand = PARETO_MIN_FRACTION * (1 + rng.pareto(PARETO_SHAPE, size=shape))
    elif sampler == "outside_box":
        demand = rng.uniform(*OUTSIDE_BOUNDS, size=shape)
    else:
        raise ValueError(f"unknown demand sampler {sampler}")
    return demand * upper


def wasserstein_bounds(demands, reference):
    """Bound the empirical L1 Wasserstein distance using nearest and independent coupling."""
    nearest_sum = independent_sum = 0.0
    for start in range(0, len(demands), DISTANCE_BATCH):
        distance = demands[start:start + DISTANCE_BATCH, None, :] - reference[None, :, :]
        np.abs(distance, out=distance)
        distance = distance.sum(axis=2)
        nearest_sum += float(distance.min(axis=1).sum())
        independent_sum += float(distance.sum())
    return nearest_sum / len(demands), independent_sum / (len(demands) * len(reference))


def _same_finite_law(demands, reference):
    """Check both the support atoms and their empirical weights exactly."""
    values, counts = np.unique(demands, axis=0, return_counts=True)
    atoms, weights = np.unique(reference, axis=0, return_counts=True)
    return np.array_equal(values, atoms) and np.array_equal(counts * len(reference), weights * len(demands))


def prepare_oos(instance, seed: int) -> tuple[DemandEvaluationSample, ...]:
    """Generate and diagnose paired streams reusable across model settings."""
    samples = []
    upper = instance.upper_demand
    mean = instance.samples.mean(axis=0)
    for sampler_id, sampler in enumerate(SAMPLERS):
        rng = np.random.default_rng(np.random.SeedSequence([SEED_NAMESPACE, seed, instance.n, instance.N, sampler_id]))
        demands = _draws(sampler, rng, upper)
        extends_box = sampler in {"shifted_pareto", "outside_box"} and bool(np.any(upper > 0))
        box_support = "extends_outside" if extends_box else "inside"
        outside = float(np.any((demands < 0) | (demands > upper), axis=1).mean())
        lower, upper_bound = (None, None) if extends_box else wasserstein_bounds(demands, instance.samples)
        saa_inside = lower == 0 and _same_finite_law(demands, instance.samples)
        deterministic_inside = bool(np.all(demands == mean))
        samples.append(DemandEvaluationSample(
            sampler, demands, box_support, outside, lower, upper_bound,
            "inside" if saa_inside else "outside", "inside" if deterministic_inside else "outside",
        ))
    return tuple(samples)


def _wasserstein_membership(sample, radius):
    if sample.box_support == "extends_outside" or sample.empirical_outside_box > 0:
        return "outside_box"
    if sample.wasserstein_lower_bound > radius + MEMBERSHIP_TOLERANCE:
        return "outside_radius"
    if sample.wasserstein_upper_bound <= radius + MEMBERSHIP_TOLERANCE:
        return "inside_empirical"
    return "unresolved"


def _profit(instance, extension, demands, x, z):
    """Compute physical sales, penalty, and zero-salvage inventory outcomes."""
    sales = np.minimum(x, demands) @ instance.revenue
    unmet = np.maximum(demands - x, 0)
    leftover = np.maximum(x - demands, 0)
    listing = float(extension.listing @ z)
    purchase = float(instance.purchase @ x)
    shortage = unmet @ extension.shortage
    stockouts = unmet > MEMBERSHIP_TOLERANCE
    chosen = z > 0.5
    ordered = float(x.sum())
    row = {
        "listing_cost": listing, "purchase_cost": purchase, "first_stage_cost": listing + purchase,
        "shortage_cost": float(shortage.mean()), "leftover_cost": float((leftover @ instance.revenue).mean()),
        "revenue": float(sales.mean()), "stockout_rate": float(stockouts.mean()),
        "stockout_rate_listed": float(stockouts[:, chosen].mean()) if chosen.any() else None,
        "spoilage_rate": float(leftover.sum(axis=1).mean() / ordered) if ordered else 0.0,
        "assortment_size": int(chosen.sum()),
    }
    return sales - listing - purchase - shortage, row


def _design_membership(method, sample, wasserstein):
    label = method.lower()
    if label == "saa":
        return sample.saa_membership
    if label in {"mean", "deterministic", "mean_demand"}:
        return sample.deterministic_membership
    return wasserstein


def evaluate_oos(instance, extension, seed: int, designs, *, prepared=None) -> list[dict]:
    """Evaluate designs on common draws and compare to their realized-profit envelope."""
    if not designs:
        return []
    samples = prepare_oos(instance, seed) if prepared is None else prepared
    records = []
    for sample in samples:
        priced = {method: _profit(instance, extension, sample.demands, np.asarray(x), np.asarray(z))
                  for method, (x, z) in designs.items()}
        best = np.maximum.reduce([profit for profit, _ in priced.values()])
        count = len(best)
        tail_count = max(1, int(np.ceil(TAIL_FRACTION * count)))
        wasserstein = _wasserstein_membership(sample, instance.radius)
        for method, (profit, costs) in priced.items():
            regret = best - profit
            records.append({
                "method": method, "sampler": sample.name, "draws": count,
                "mean_profit": float(profit.mean()), "std": float(profit.std()),
                "lower_tail_average": float(np.partition(profit, tail_count - 1)[:tail_count].mean()),
                "mean_regret": float(regret.mean()), "p95_regret": float(np.quantile(regret, 1 - TAIL_FRACTION)),
                "tail_regret": float(np.partition(regret, count - tail_count)[-tail_count:].mean()),
                "box_support": sample.box_support, "empirical_outside_box": sample.empirical_outside_box,
                "wasserstein_lower_bound": sample.wasserstein_lower_bound,
                "wasserstein_upper_bound": sample.wasserstein_upper_bound,
                "wasserstein_membership": wasserstein, "saa_membership": sample.saa_membership,
                "deterministic_membership": sample.deterministic_membership,
                "design_membership": _design_membership(method, sample, wasserstein), **costs,
            })
    return records
