"""Shared first-stage model for the robust optimization methods."""

import numpy as np
import pulp

from .instance import Instance
from .recourse import add_recourse


class Master:
    """Facility opening, capacity, and the recourse cost epigraph."""

    def __init__(self, instance: Instance, name: str):
        self.instance = instance
        self.problem = pulp.LpProblem(name, pulp.LpMinimize)
        self.y = [pulp.LpVariable(f"y_{i}", cat=pulp.LpBinary) for i in range(instance.I)]
        self.z = [pulp.LpVariable(f"z_{i}", lowBound=0) for i in range(instance.I)]
        self.eta = pulp.LpVariable("eta", lowBound=0)
        for i in range(instance.I):
            self.problem += self.z[i] <= instance.K[i] * self.y[i], f"open_{i}"
        self.problem += pulp.lpDot(instance.f, self.y) + pulp.lpDot(instance.a, self.z) + self.eta

    def add_scenario(self, demand, name: str) -> None:
        """Add a full transportation recourse block to the epigraph."""
        _, _, cost = add_recourse(self.problem, self.instance, self.z, demand, name)
        self.problem += self.eta >= cost, f"recourse_cost_{name}"

    def decisions(self) -> tuple[np.ndarray, np.ndarray]:
        """Extract first-stage decisions and enforce linking bounds within solver roundoff."""
        opened = np.array([0 if v.value() is None else round(v.value()) for v in self.y])
        capacity = np.clip([v.value() for v in self.z], 0, self.instance.K * opened)
        return opened, capacity
