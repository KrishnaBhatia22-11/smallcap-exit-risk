"""Prepare the facts of a jump for a model. The plan is in docs/model_plan_phase7.md.

Every number is learned from the learning jumps only: the middle value for a missing fact, the two
points where extremes are cut off, the average and the spread. No ending is ever looked at.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from statistics import fmean
from typing import Any

import numpy as np
from numpy.typing import NDArray

from exitrisk.evaluate.resample import point
from exitrisk.models.rule import Facts

Numbers = NDArray[np.float64]
MIDDLE = 0.5
NO_SPREAD = 1e-12


@dataclass(frozen=True)
class Scale:
    """How one fact is changed: a logarithm of `plus` + the value, which is at least `least`."""

    log: bool = False
    plus: float = 0.0
    least: float = -math.inf
    cut: bool = True


PLAIN = Scale()
SCALES: dict[str, Scale] = {
    "own_return": Scale(log=True, plus=1.0),
    "market_return": PLAIN,
    "largest_day_share": PLAIN,
    "fall_from_high": PLAIN,
    "swing_before": Scale(log=True, least=0.0001),
    "swing_during": Scale(log=True, least=0.0001),
    "turnover_multiple": Scale(log=True, least=0.01),
    "turnover_vs_market": Scale(log=True, least=0.001),
    "upper_locked_days": Scale(log=True, plus=1.0, cut=False),
    "lower_locked_days": Scale(log=True, plus=1.0, cut=False),
    "raw_price": Scale(log=True),
    "price_vs_past_high": Scale(log=True, plus=1.0, least=-0.99),
    "market_jump_share": PLAIN,
    "trade_to_trade": Scale(cut=False),
}


def rescale(name: str, value: float) -> float:
    """Change the scale of one fact."""
    scale = SCALES[name]
    bounded = max(float(value), scale.least)
    return math.log(scale.plus + bounded) if scale.log else bounded


def back(name: str, value: float) -> float:
    """The fact as people know it."""
    scale = SCALES[name]
    return math.exp(value) - scale.plus if scale.log else value


@dataclass(frozen=True)
class Line:
    """What was learned about one fact. `low` and `high` are empty if it is not cut off.

    `lowest` and `highest` are the ends of what was seen. They only serve to warn.
    """

    name: str
    fill: float
    low: float | None
    high: float | None
    average: float
    spread: float
    lowest: float
    highest: float

    def cut(self, value: float) -> float:
        """Bring a value back to the two points."""
        if self.low is None or self.high is None:
            return value
        return min(max(value, self.low), self.high)

    def prepared(self, value: float | None) -> float:
        """The number that the model sees."""
        known = self.fill if value is None else rescale(self.name, value)
        return (self.cut(known) - self.average) / self.spread if self.spread else 0.0

    def outside(self, value: float) -> bool:
        """True if the value was cut off, or if no learning jump had one so low or high."""
        known = rescale(self.name, value)
        return self.cut(known) != known or not self.lowest <= known <= self.highest


@dataclass(frozen=True)
class Preparation:
    """What was learned about every fact, in the order of the model."""

    lines: tuple[Line, ...]

    @property
    def names(self) -> tuple[str, ...]:
        """The facts."""
        return tuple(line.name for line in self.lines)

    def table(self, rows: Sequence[Facts]) -> Numbers:
        """One row of prepared numbers for each jump."""
        found = [[line.prepared(row[line.name]) for line in self.lines] for row in rows]
        return np.array(found, dtype=np.float64).reshape(len(rows), len(self.lines))

    def as_list(self) -> list[dict[str, Any]]:
        """For the saved file."""
        return [asdict(line) for line in self.lines]


def read_preparation(saved: Sequence[Mapping[str, Any]]) -> Preparation:
    """Read a saved preparation."""
    return Preparation(tuple(Line(**line) for line in saved))


def learn_line(name: str, rows: Sequence[Facts], tail: float) -> Line:
    """Learn the numbers of one fact."""
    known = sorted(rescale(name, value) for row in rows if (value := row[name]) is not None)
    fill = point(known, MIDDLE)
    every = sorted([*known, *[fill] * (len(rows) - len(known))])
    low = high = None
    if SCALES[name].cut:
        low, high = point(every, tail), point(every, 1 - tail)
    unscaled = Line(name, fill, low, high, 0.0, 1.0, every[0], every[-1])
    values = [unscaled.cut(value) for value in every]
    average = fmean(values)
    spread = math.sqrt(fmean((value - average) ** 2 for value in values))
    return replace(unscaled, average=average, spread=spread if spread > NO_SPREAD else 0.0)


def learn_preparation(names: Sequence[str], rows: Sequence[Facts], tail: float) -> Preparation:
    """Learn the numbers of every fact from the learning jumps."""
    return Preparation(tuple(learn_line(name, rows, tail) for name in names))
