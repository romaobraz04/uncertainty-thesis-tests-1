"""Single-cut Benders decomposition for robust location and transportation."""

from .decomposition import DecompositionResult, _solve_decomposition
from .instance import Instance


def solve_benders(
    instance: Instance, gamma: int, *, time_limit: float | None = None
) -> DecompositionResult:
    """Solve from an empty master using one dual cut per nonterminal iteration."""
    return _solve_decomposition(instance, gamma, use_scenarios=False, time_limit=time_limit)
