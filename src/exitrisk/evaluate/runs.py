"""The fixed list of sensitivity runs."""

from dataclasses import dataclass, replace

from exitrisk.config import Definitions


@dataclass(frozen=True)
class Run:
    """The three values that can change between runs."""

    name: str
    excess_threshold: float
    crash_fall: float
    window_days: int


def sensitivity_runs(rules: Definitions) -> list[Run]:
    """Return the base run, then every run that changes exactly one value."""
    base = Run(
        "base", rules.jump.excess_threshold, rules.outcome.crash_fall, rules.outcome.window_days
    )
    tried = rules.sensitivity
    changes = [
        *(replace(base, name=f"jump {v}", excess_threshold=v) for v in tried.excess_threshold),
        *(replace(base, name=f"crash {v}", crash_fall=v) for v in tried.crash_fall),
        *(replace(base, name=f"window {v}", window_days=v) for v in tried.window_days),
    ]
    return [base, *(run for run in changes if replace(run, name=base.name) != base)]
