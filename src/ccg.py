"""Column-and-constraint generation for robust location and transportation."""

from .decomposition import DecompositionResult, _solve_decomposition
from .instance import Instance


def solve_ccg(
    instance: Instance, gamma: int, *, time_limit: float | None = None
) -> DecompositionResult:
    """Solve from the nominal scenario by adding worst-case recourse blocks."""
    return _solve_decomposition(instance, gamma, use_scenarios=True, time_limit=time_limit)
