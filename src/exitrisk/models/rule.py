"""Simple rules that a person can use. The plan is in docs/rule_plan_phase6.md.

A rule learns its cut points from the facts of earlier jumps, and never from how they ended. Only
the nine boxes of R2 also learn how often each box ended badly. Every rule gives a level of risk,
and a higher level is riskier.
"""

import math
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from exitrisk.evaluate.resample import point

SAME = 1e-9
EASY = (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0)
Facts = Mapping[str, float | None]


class MissingFactError(ValueError):
    """A rule cannot score a jump without one of its facts."""


@dataclass(frozen=True)
class Jump:
    """One jump: which one it is, what was known on its day, and how it ended."""

    stock: str
    day: int
    date: date
    facts: Facts
    bad: bool

    @property
    def quarter(self) -> str:
        """For example 2018-Q1."""
        return f"{self.date.year}-Q{(self.date.month + 2) // 3}"


def easy_number(value: float) -> float:
    """The nearest of 1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, and ten times or a tenth of these.

    Nearest by ratio. In a dead heat the lower one.
    """
    power = math.floor(math.log10(value))
    numbers = [round(step * 10.0**p, 12) for p in range(power - 1, power + 2) for step in EASY]
    return min(numbers, key=lambda number: (round(abs(math.log(number / value)), 12), number))


def nearest_step(step: float) -> Callable[[float], float]:
    """Round to the nearest multiple of a step."""
    return lambda value: round(math.floor(value / step + 0.5) * step, 12)


ROUNDING: dict[str, Callable[[float], float]] = {
    "raw_price": easy_number,
    "turnover_multiple": easy_number,
    "turnover_vs_market": easy_number,
    "own_return": nearest_step(0.05),
    "swing_before": nearest_step(0.005),
}


def under(value: float, cut: float) -> bool:
    """Strictly under. Equal within one part in a billion is not under."""
    return value < cut * (1 - SAME)


@dataclass(frozen=True)
class Fact:
    """One yes-or-no fact of a points card. `low` means that the lower side is the riskier one.

    `share` says which point of the learning jumps gives the cut. `fixed` is a cut by reasoning.
    """

    name: str
    low: bool
    share: float = 0.0
    fixed: float | None = None

    def holds(self, value: float, cut: float) -> bool:
        """Yes or no."""
        return under(value, cut) == self.low


THIRD = 1 / 3
CARDS = {
    "R3": (
        Fact("raw_price", True, THIRD),
        Fact("swing_before", False, 2 * THIRD),
        Fact("turnover_vs_market", True, THIRD),
        Fact("own_return", False, 2 * THIRD),
    ),
    "trapped": (
        Fact("upper_locked_days", False, fixed=1.0),
        Fact("turnover_vs_market", True, THIRD),
    ),
}
BOXES = ("own_return", "turnover_multiple")
PRICE = "raw_price"
CANDIDATES = ("R0", "R1", "R2", "R3")  # From simple to hard.
NEEDS: dict[str, tuple[str, ...]] = {
    "R0": (),
    "R1": (PRICE,),
    "R2": BOXES,
    **{name: tuple(fact.name for fact in card) for name, card in CARDS.items()},
}
CRASH_FACTS = tuple(dict.fromkeys(name for rule in CANDIDATES for name in NEEDS[rule]))
GROUPS = ("low", "medium", "high")
EVERYBODY = "everybody"


@dataclass(frozen=True)
class Learned:
    """A rule with its numbers filled in."""

    name: str
    cuts: dict[str, tuple[float, ...]]
    boxes: dict[str, float] = field(default_factory=dict)
    high_from: float | None = None
    low_to: float | None = None

    def fact(self, facts: Facts, name: str) -> float:
        """One fact. A missing one stops the scoring."""
        value = facts.get(name)
        if value is None or not math.isfinite(value):
            raise MissingFactError(f"{self.name} needs `{name}`, and it is missing")
        return float(value)

    def box(self, facts: Facts) -> str:
        """The box of R2, for example 2-0: the highest rise with the lowest turnover."""
        places = [
            sum(not under(self.fact(facts, name), cut) for cut in self.cuts[name]) for name in BOXES
        ]
        return "-".join(map(str, places))

    def answers(self, facts: Facts) -> dict[str, bool]:
        """The yes-or-no facts of a points card."""
        return {
            fact.name: fact.holds(self.fact(facts, fact.name), self.cuts[fact.name][0])
            for fact in CARDS[self.name]
        }

    def level(self, facts: Facts) -> float:
        """The level of risk. Higher is riskier."""
        if self.name == "R0":
            return 0.0
        if self.name == "R1":
            price = self.fact(facts, PRICE)
            return float(sum(under(price, cut) for cut in self.cuts[PRICE]))
        if self.name == "R2":
            return self.boxes[self.box(facts)]
        return float(sum(self.answers(facts).values()))

    def group(self, level: float) -> str:
        """Low, medium or high."""
        if self.high_from is None:
            return EVERYBODY
        if level >= self.high_from:
            return "high"
        return "low" if self.low_to is not None and level <= self.low_to else "medium"

    def as_dict(self) -> dict[str, Any]:
        """For the saved file."""
        return {
            "name": self.name,
            "cuts": {name: list(cuts) for name, cuts in self.cuts.items()},
            "boxes": self.boxes,
            "high_from": self.high_from,
            "low_to": self.low_to,
        }


def from_dict(saved: Mapping[str, Any]) -> Learned:
    """Read a saved rule."""
    return Learned(
        name=saved["name"],
        cuts={name: tuple(cuts) for name, cuts in saved["cuts"].items()},
        boxes=dict(saved["boxes"]),
        high_from=saved["high_from"],
        low_to=saved["low_to"],
    )


def cut_points(jumps: Sequence[Jump], name: str, shares: Sequence[float]) -> tuple[float, ...]:
    """Easy numbers near these points of the learning jumps. Two equal ones become one."""
    values = sorted(float(v) for jump in jumps if (v := jump.facts[name]) is not None)
    return tuple(sorted({ROUNDING[name](point(values, share)) for share in shares}))


def group_edges(
    levels: Sequence[float], high_share: float, low_share: float
) -> tuple[float, float | None]:
    """Where *high* begins and where *low* ends. Whole levels are taken from both sides."""
    counts, total = Counter(levels), len(levels)

    def closer(taken: int, more: int, wanted: float) -> bool:
        return abs((taken + more) / total - wanted) < abs(taken / total - wanted) - SAME

    order = sorted(counts, reverse=True)
    high, taken = order[0], counts[order[0]]
    for level in order[1:]:
        if not closer(taken, counts[level], high_share):
            break
        high, taken = level, taken + counts[level]
    low, taken = None, 0
    for level in reversed(order):
        if level >= high or not closer(taken, counts[level], low_share):
            break
        low, taken = level, taken + counts[level]
    return high, low


@dataclass(frozen=True)
class RuleNumbers:
    """The numbers of the plan that are no cut points."""

    window_days: int
    high_share: float
    low_share: float
    least_in_box: int


def learn(name: str, jumps: Sequence[Jump], numbers: RuleNumbers) -> Learned:
    """Fill in the numbers of one rule from the learning jumps."""
    cuts: dict[str, tuple[float, ...]] = {}
    boxes: dict[str, float] = {}
    if name == "R0":
        return Learned(name, cuts)
    if name == "R1":
        cuts = {PRICE: cut_points(jumps, PRICE, (0.2, 0.4, 0.6, 0.8))}
    elif name == "R2":
        cuts = {fact: cut_points(jumps, fact, (THIRD, 2 * THIRD)) for fact in BOXES}
        boxes = _box_rates(jumps, Learned(name, cuts), numbers.least_in_box)
    else:
        cuts = {
            fact.name: cut_points(jumps, fact.name, (fact.share,))
            if fact.fixed is None
            else (fact.fixed,)
            for fact in CARDS[name]
        }
    rule = Learned(name, cuts, boxes)
    levels = [rule.level(jump.facts) for jump in jumps]
    high, low = group_edges(levels, numbers.high_share, numbers.low_share)
    return Learned(name, cuts, boxes, high, low)


def _box_rates(jumps: Sequence[Jump], rule: Learned, least: int) -> dict[str, float]:
    """How often each box ended badly. A box with few jumps gets the rate of all jumps."""
    counts: dict[str, list[bool]] = defaultdict(list)
    for jump in jumps:
        counts[rule.box(jump.facts)].append(jump.bad)
    every = sum(jump.bad for jump in jumps) / len(jumps)
    first, second = (range(len(rule.cuts[name]) + 1) for name in BOXES)
    names = [f"{one}-{two}" for one in first for two in second]
    return {
        name: sum(counts[name]) / len(counts[name]) if len(counts[name]) >= least else every
        for name in names
    }


def learning_jumps(
    jumps: Sequence[Jump], year: int, first_day: int, numbers: RuleNumbers
) -> list[Jump]:
    """Jumps of earlier years whose longest possible window ends before the test year begins."""
    return [
        jump
        for jump in jumps
        if jump.date.year < year and jump.day + numbers.window_days < first_day
    ]


def choose(scores: Mapping[str, float], within: float) -> str:
    """The simplest candidate that is within this distance of the best one."""
    best = max(scores.values())
    return next(name for name in CANDIDATES if scores[name] >= best - within - SAME)
