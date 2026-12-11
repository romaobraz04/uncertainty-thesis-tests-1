"""Certify population membership for the newsvendor hold-out samplers."""

import argparse
from pathlib import Path

import numpy as np

from .experiment_summary import _read, _write
from .news_experiments import ROOT
from .news_extension import make_extension
from .news_oos import MEMBERSHIP_TOLERANCE, SHIFT_BOUNDS, TRAINING_BOX_FRACTION


FIELDS = (
    "n", "N", "seed", "radius", "sampler", "wasserstein_l1_lower_bound",
    "dr_population_membership", "saa_population_membership", "mean_population_membership", "certificate",
)


def uniform_marginal_lower_bound(reference, uniform_low, uniform_high):
    """Sum exact marginal W1 distances, a lower bound for any joint L1 coupling.

    Each empirical quantile is constant between consecutive sample-probability
    knots. The uniform quantile is affine there. Integrating their absolute
    difference gives a trapezoid, or two triangles if it changes sign.
    """
    count = len(reference)
    ordered = np.sort(reference, axis=0)
    probabilities = np.arange(count + 1)[:, None] / count
    knots = uniform_low + probabilities * (uniform_high - uniform_low)
    left, right = knots[:-1] - ordered, knots[1:] - ordered
    heights = np.abs(left) + np.abs(right)
    areas = 0.5 * heights
    crosses = left * right < 0
    areas[crosses] = (left[crosses] ** 2 + right[crosses] ** 2) / (2 * heights[crosses])
    return float(areas.sum() / count)


def _membership_rows(results):
    """Deduplicate evaluated base configurations over shelf and design method."""
    seen = {}
    for row in _read(results / "news_oos.csv"):
        if row["status"] == "ok" and row["method"] == "DR" and float(row["penalty_scale"]) == 1:
            key = tuple(int(row[x]) for x in ("n", "N", "seed")) + (float(row["radius"]), row["sampler"])
            seen.setdefault(key, float(row["tightness"]))
    for (n, N, seed, radius, sampler), tightness in sorted(seen.items()):
        instance, _ = make_extension(n, N, seed, radius, tightness)
        bound = None
        if sampler in {"shifted_pareto", "outside_box"}:
            verdict = "outside_support"
            certificate = "Positive probability above the robust demand box"
        else:
            fractions = SHIFT_BOUNDS if sampler == "mean_shift" else (0.0, TRAINING_BOX_FRACTION)
            low, high = (fraction * instance.upper_demand for fraction in fractions)
            bound = uniform_marginal_lower_bound(instance.samples, low, high)
            verdict = "outside_radius" if bound > radius + MEMBERSHIP_TOLERANCE else "unresolved"
            certificate = "Sum of exact uniform-to-empirical marginal Wasserstein distances"
        yield dict(n=n, N=N, seed=seed, radius=radius, sampler=sampler,
                   wasserstein_l1_lower_bound=bound, dr_population_membership=verdict,
                   saa_population_membership="outside_discrete_support",
                   mean_population_membership="outside_point_support", certificate=certificate)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    rows = list(_membership_rows(args.results_dir))
    _write(args.results_dir / "news_oos_membership.csv", list(FIELDS), rows)
    print(f"Population membership certificates: {len(rows)}")


if __name__ == "__main__":
    main()
