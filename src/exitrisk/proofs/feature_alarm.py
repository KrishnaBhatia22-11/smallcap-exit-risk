"""An alarm for leaks: does one feature alone separate crashed from other jumps too well?

It never chooses, drops or changes a feature. It uses train only.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import polars as pl

from exitrisk.checks.feature_facts import ranks


@dataclass(frozen=True)
class AlarmLine:
    """One feature. `auc` is the chance that a crashed jump has the higher value."""

    name: str
    jumps: int
    crashed: int
    auc: float | None
    strength: float | None
    rings: bool


def auc(values: Sequence[float | None], crashed: Sequence[bool]) -> float | None:
    """The chance that a crashed jump has a higher value than another one. Ties count half."""
    known = [(v, c) for v, c in zip(values, crashed, strict=True) if v is not None]
    bad = sum(c for _, c in known)
    good = len(known) - bad
    if not bad or not good:
        return None
    places = ranks([v for v, _ in known])
    total = sum(place for place, (_, c) in zip(places, known, strict=True) if c)
    return (total - bad * (bad + 1) / 2) / (bad * good)


def single_feature_aucs(
    inputs: pl.DataFrame, crashed: Sequence[bool], line: float
) -> list[AlarmLine]:
    """One line for each column."""
    found = []
    for name in inputs.columns:
        values = inputs[name].cast(pl.Float64).to_list()
        known = [c for v, c in zip(values, crashed, strict=True) if v is not None]
        value = auc(values, crashed)
        strength = None if value is None else max(value, 1 - value)
        rings = strength is not None and strength > line
        found.append(AlarmLine(name, len(known), sum(known), value, strength, rings))
    return found
