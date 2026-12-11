"""Select sampled demand scenarios by random sampling or Euclidean k-medoids."""

from operator import index

import numpy as np
from numpy.typing import ArrayLike, NDArray


KMEDOIDS_MAX_ITERATIONS = 100
DISTANCE_BLOCK_ROWS = 256


def _validate(demands: ArrayLike, k: int) -> tuple[NDArray[np.float64], int]:
    points = np.asarray(demands, dtype=float)
    if points.ndim != 2 or not all(points.shape) or not np.isfinite(points).all():
        raise ValueError("demands must be a nonempty finite scenario matrix")
    if isinstance(k, (bool, np.bool_)):
        raise ValueError("k must be an integer between one and the number of scenarios")
    try:
        k = index(k)
    except TypeError as error:
        raise ValueError("k must be an integer between one and the number of scenarios") from error
    if not 1 <= k <= len(points):
        raise ValueError("k must be an integer between one and the number of scenarios")
    return points, k


def random_subset(demands: ArrayLike, k: int, rng: np.random.Generator) -> NDArray[np.int_]:
    """Draw k distinct scenario indices uniformly without replacement."""
    points, k = _validate(demands, k)
    return np.sort(rng.choice(len(points), size=k, replace=False))


def _initialize(points: NDArray[np.float64], k: int, rng: np.random.Generator) -> NDArray[np.int_]:
    """Draw a first medoid uniformly, then sample by squared nearest distances."""
    medoids = np.empty(k, dtype=int)
    nearest = np.full(len(points), np.inf)
    available = np.ones(len(points), dtype=bool)
    medoids[0] = rng.integers(len(points))
    for step in range(1, k):
        previous = medoids[step - 1]
        available[previous] = False
        delta = points - points[previous]
        np.minimum(nearest, np.einsum("ij,ij->i", delta, delta), out=nearest)
        nearest[previous] = 0
        total = nearest.sum()
        if total > 0:
            medoids[step] = rng.choice(len(points), p=nearest / total)
        else:
            medoids[step] = rng.choice(np.flatnonzero(available))
    return medoids


def _distances(points, norms, centers, center_norms):
    """Compute one block of Euclidean distances."""
    squared = np.einsum("ij,kj->ik", points, centers)
    squared *= -2
    squared += norms[:, None]
    squared += center_norms
    np.maximum(squared, 0, out=squared)
    return np.sqrt(squared, out=squared)


def _assign(points, norms, medoids):
    """Assign to the nearest medoid and keep each medoid in its own cluster."""
    labels = np.empty(len(points), dtype=int)
    centers, center_norms = points[medoids], norms[medoids]
    for start in range(0, len(points), DISTANCE_BLOCK_ROWS):
        block = slice(start, start + DISTANCE_BLOCK_ROWS)
        labels[block] = _distances(points[block], norms[block], centers, center_norms).argmin(axis=1)
    labels[medoids] = np.arange(len(medoids))
    return labels


def _cluster_medoid(points, norms, members, previous):
    """Choose the member with the lowest sum of distances to the cluster."""
    cluster, cluster_norms = points[members], norms[members]
    costs = np.empty(len(members))
    for start in range(0, len(members), DISTANCE_BLOCK_ROWS):
        block = slice(start, start + DISTANCE_BLOCK_ROWS)
        distances = _distances(cluster[block], cluster_norms[block], cluster, cluster_norms)
        costs[block] = distances.sum(axis=1)
    best = costs.argmin()
    if costs[best] < costs[np.searchsorted(members, previous)]:
        return members[best]
    return previous


def kmedoids_subset(demands: ArrayLike, k: int, rng: np.random.Generator) -> NDArray[np.int_]:
    """Alternate nearest assignment and exact within-cluster medoid updates.

    Seeded k-medoids++ initialization uses squared Euclidean distances. Updates
    minimize sums of Euclidean distances, keeping incumbent medoids on ties.
    Stop at a fixed point or the iteration cap and return original row indices.
    Distance storage is bounded by the block height times the scenario count.
    """
    points, k = _validate(demands, k)
    if k == len(points):
        return np.arange(k)

    # Centering preserves distances and reduces cancellation in squared norms.
    points = points - points.mean(axis=0)
    norms = np.einsum("ij,ij->i", points, points)
    medoids = _initialize(points, k, rng)
    for _ in range(KMEDOIDS_MAX_ITERATIONS):
        labels = _assign(points, norms, medoids)
        updated = np.array([_cluster_medoid(points, norms, np.flatnonzero(labels == label), previous)
                            for label, previous in enumerate(medoids)])
        if np.array_equal(updated, medoids):
            break
        medoids = updated
    return np.sort(medoids)
