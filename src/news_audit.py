"""Per-call timing and wall-clock validation for the newsvendor experiments."""

import os
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import perf_counter, time


THREADS = 1
CLOCK_TOLERANCE_SECONDS = 2.0
_active = ContextVar("news_experiment_audit", default=None)


class ClockJump(RuntimeError):
    """The elapsed clocks disagree enough to invalidate the timing measurement."""


def _awake_clock():
    if os.name == "nt":
        import ctypes

        ticks = ctypes.c_uint64()
        if ctypes.windll.kernel32.QueryUnbiasedInterruptTime(ctypes.byref(ticks)):
            return ticks.value / 10_000_000
    return None


def _clocks():
    return perf_counter(), time(), _awake_clock()


@dataclass
class Measurement:
    """Timing of a single model construction, optimization, or pricing call."""

    role: str
    build_time: float = 0.0
    solver_time: float = 0.0
    overhead_time: float = 0.0
    elapsed: float = 0.0
    clock_jump: str = ""
    threads: int = THREADS


@dataclass
class Audit:
    calls: list[Measurement] = field(default_factory=list)
    start: tuple = field(default_factory=_clocks)

    def check(self):
        """Reject timing across wall-clock corrections or Windows standby."""
        tick, wall, awake = _clocks()
        tick0, wall0, awake0 = self.start
        elapsed = tick - tick0
        disagreements = [abs(elapsed - (wall - wall0))]
        if awake0 is not None and awake is not None:
            disagreements.append(abs(elapsed - (awake - awake0)))
        difference = max(disagreements)
        if difference > CLOCK_TOLERANCE_SECONDS:
            raise ClockJump(f"Clock disagreement {difference:.3f} seconds")


@contextmanager
def audited_run():
    """Collect measurements in an independent worker context."""
    audit = Audit()
    token = _active.set(audit)
    try:
        yield audit
        audit.check()
    finally:
        _active.reset(token)


@contextmanager
def profile_call(role):
    """Record a call and check for clock jumps before resuming the algorithm."""
    record = Measurement(role)
    audit = _active.get()
    if audit is not None:
        audit.check()
    start = perf_counter()
    try:
        yield record
    finally:
        record.elapsed = perf_counter() - start
        if role == "model_build" and record.build_time == 0:
            record.build_time = record.elapsed
        record.overhead_time = max(0.0, record.elapsed - record.build_time - record.solver_time)
        if audit is not None:
            audit.calls.append(record)
            try:
                audit.check()
            except ClockJump as error:
                record.clock_jump = str(error)
                raise
