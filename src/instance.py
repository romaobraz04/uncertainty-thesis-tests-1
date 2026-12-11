"""Data and seeded generation for the location-transportation problem."""

from dataclasses import dataclass
from itertools import combinations
from numbers import Integral

import numpy as np


FIXED_COST_SCALE = 0.45
CAPACITY_COST_SCALE = 0.30
COORDINATE_BOUNDS = (0, 1)
COORDINATE_DIMENSIONS = 2
DISTANCE_SCALE = 10
NOMINAL_DEMAND_BOUNDS = (20, 60)
DEMAND_DEVIATION_SCALE = 0.5
FACILITY_LIMIT_BOUNDS = (0.4, 0.8)
SHORTAGE_PENALTY_SCALE = 5


@dataclass(frozen=True)
class Instance:
    """Problem arrays indexed by facility, customer, or both for c."""

    f: np.ndarray
    a: np.ndarray
    K: np.ndarray
    c: np.ndarray
    dbar: np.ndarray
    dhat: np.ndarray
    p: np.ndarray

    def __post_init__(self):
        c = np.asarray(self.c, dtype=float)
        if c.ndim != 2 or not all(c.shape):
            raise ValueError("c must have shape (I, J) with I and J positive")
        facilities, customers = c.shape
        shapes = {
            "f": (facilities,), "a": (facilities,), "K": (facilities,), "c": c.shape,
            "dbar": (customers,), "dhat": (customers,), "p": (customers,),
        }
        for name, shape in shapes.items():
            array = np.array(getattr(self, name), dtype=float, copy=True)
            if array.shape != shape or not np.isfinite(array).all() or (array < 0).any():
                raise ValueError(f"{name} must be finite, nonnegative, and have shape {shape}")
            array.setflags(write=False)
            object.__setattr__(self, name, array)

    @property
    def I(self) -> int:
        """Number of facilities."""
        return self.c.shape[0]

    @property
    def J(self) -> int:
        """Number of customers."""
        return self.c.shape[1]

    def demand(self, g) -> np.ndarray:
        """Map a vector of deviations in the unit box to customer demand."""
        g = np.asarray(g, dtype=float)
        if g.shape != (self.J,) or not np.isfinite(g).all() or ((g < 0) | (g > 1)).any():
            raise ValueError(f"g must have shape ({self.J},) and take values in [0, 1]")
        return self.dbar + self.dhat * g


def validate_gamma(gamma: int) -> int:
    """Validate the integer budget, which may exceed the number of customers."""
    if isinstance(gamma, bool) or not isinstance(gamma, Integral) or gamma < 0:
        raise ValueError("gamma must be a nonnegative integer")
    return int(gamma)


def budget_scenarios(n_customers: int, gamma: int):
    """Yield the binary scenarios with at most gamma deviations."""
    budget = min(validate_gamma(gamma), n_customers)
    for size in range(budget + 1):
        for customers in combinations(range(n_customers), size):
            g = np.zeros(n_customers, dtype=int)
            g[list(customers)] = 1
            yield g


def generate_instance(I: int, J: int, seed: int) -> Instance:
    """Draw geometry, demand, and facility limits with a local seeded RNG."""
    if any(isinstance(n, bool) or not isinstance(n, Integral) or n < 1 for n in (I, J)):
        raise ValueError("I and J must be positive integers")

    rng = np.random.default_rng(seed)
    facilities = rng.uniform(*COORDINATE_BOUNDS, size=(I, COORDINATE_DIMENSIONS))
    customers = rng.uniform(*COORDINATE_BOUNDS, size=(J, COORDINATE_DIMENSIONS))
    c = DISTANCE_SCALE * np.linalg.norm(facilities[:, None, :] - customers[None, :, :], axis=2)
    demand_low, demand_high = NOMINAL_DEMAND_BOUNDS
    dbar = rng.integers(demand_low, demand_high + 1, J)
    K = rng.uniform(*FACILITY_LIMIT_BOUNDS, size=I) * dbar.sum()
    f = np.full(I, FIXED_COST_SCALE * c.mean() * dbar.sum() / I)
    a = np.full(I, CAPACITY_COST_SCALE * c.mean())
    return Instance(f, a, K, c, dbar, DEMAND_DEVIATION_SCALE * dbar, SHORTAGE_PENALTY_SCALE * c.max(axis=0))
