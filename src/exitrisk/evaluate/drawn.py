"""Ranges for scores that need a new order in every draw.

A draw says how often each jump counts: as often as its quarter was drawn, or that times as often as
its stock was drawn. The scores are those of `ranking.py`, worked out for many draws at once.
"""

import random
from collections import Counter
from collections.abc import Callable, Hashable, Sequence
from dataclasses import dataclass
from math import isqrt

import numpy as np
from numpy.typing import NDArray

from exitrisk.evaluate.resample import Interval, Resampling, cut

Numbers = NDArray[np.float64]
Places = NDArray[np.intp]


@dataclass(frozen=True)
class Draws:
    """How often each quarter, and each stock, was drawn. One line for each draw."""

    quarters: Numbers
    stocks: Numbers | None
    quarter_of: Places
    stock_of: Places

    def weights(self, part: slice) -> Numbers:
        """How often each jump counts, for these draws."""
        found: Numbers = self.quarters[part][:, self.quarter_of]
        if self.stocks is not None:
            found = found * self.stocks[part][:, self.stock_of]
        return found


def _places(names: Sequence[str]) -> tuple[list[str], Places]:
    known = sorted(set(names))
    place = {name: number for number, name in enumerate(known)}
    return known, np.array([place[name] for name in names], dtype=np.intp)


def make_draws(
    quarters: Sequence[str], stocks: Sequence[str], how: Resampling, two_ways: bool
) -> Draws | None:
    """Draw whole quarters, or quarters and stocks. None with fewer than two of either."""
    first, quarter_of = _places(quarters)
    second, stock_of = _places(stocks)
    if len(first) <= 1 or (two_ways and len(second) <= 1):
        return None
    source = random.Random(how.seed)
    times = np.zeros((how.draws, len(first)))
    stock_times = np.zeros((how.draws, len(second))) if two_ways else None
    for draw in range(how.draws):
        for name, count in Counter(source.choices(range(len(first)), k=len(first))).items():
            times[draw, name] = count
        if stock_times is not None:
            drawn = source.choices(range(len(second)), k=len(second))
            stock_times[draw] = np.bincount(drawn, minlength=len(second))
    return Draws(times, stock_times, quarter_of, stock_of)


@dataclass(frozen=True)
class Part:
    """One stratum: its jumps from safe to risky, and where each level of risk begins."""

    places: Places
    starts: Places
    bad: Numbers


def split(
    strata: Sequence[Hashable | None], levels: Sequence[float], bad: Sequence[bool]
) -> list[Part]:
    """Jumps are put in order only inside their stratum. None leaves a jump out."""
    parts = []
    for name in dict.fromkeys(strata):
        if name is None:
            continue
        inside = [place for place, other in enumerate(strata) if other == name]
        inside.sort(key=lambda place: levels[place])
        starts = [
            number
            for number, place in enumerate(inside)
            if number == 0 or levels[place] != levels[inside[number - 1]]
        ]
        parts.append(
            Part(
                np.array(inside, dtype=np.intp),
                np.array(starts, dtype=np.intp),
                np.array([bad[place] for place in inside], dtype=np.float64),
            )
        )
    return parts


def _levels(part: Part, weights: Numbers) -> tuple[Numbers, Numbers]:
    """Jumps and bad endings of each level, for each draw."""
    own = weights[:, part.places]
    return (
        np.add.reduceat(own, part.starts, axis=1),
        np.add.reduceat(own * part.bad, part.starts, axis=1),
    )


def _divide(above: Numbers, below: Numbers) -> Numbers:
    return np.divide(above, below, out=np.full_like(above, np.nan), where=below > 0)


Measure = Callable[[Sequence[Part], Numbers], Numbers]


def found_at_the_top(share: float) -> Measure:
    """The main score: the share of bad endings among the riskiest `share` of each stratum."""

    def measure(parts: Sequence[Part], weights: Numbers) -> Numbers:
        found, every = np.zeros(len(weights)), np.zeros(len(weights))
        for part in parts:
            jumps, bad = _levels(part, weights)
            total = jumps.sum(axis=1, keepdims=True)
            above = total - np.cumsum(jumps, axis=1)
            taken = np.clip(share * total - above, 0, jumps)
            found += np.nansum(bad * _divide(taken, jumps), axis=1)
            every += bad.sum(axis=1)
        return _divide(found, every)

    return measure


def pairs_in_order(parts: Sequence[Part], weights: Numbers) -> Numbers:
    """AUC: the share of pairs of one stratum in which the bad jump stands higher. Ties: half."""
    right, every = np.zeros(len(weights)), np.zeros(len(weights))
    for part in parts:
        jumps, bad = _levels(part, weights)
        good = jumps - bad
        up_to = np.cumsum(good, axis=1)
        right += (bad * np.mean([up_to, up_to - good], axis=0)).sum(axis=1)
        every += bad.sum(axis=1) * good.sum(axis=1)
    return _divide(right, every)


def over_draws(parts: Sequence[Part], draws: Draws, measure: Measure) -> Numbers:
    """The score in every draw. They are taken in small packs, so that little memory is needed."""
    many = len(draws.quarters)
    pack = isqrt(many)
    starts = range(0, many, pack)
    return np.concatenate(
        [measure(parts, draws.weights(slice(start, start + pack))) for start in starts]
    )


def once(parts: Sequence[Part], jumps: int, measure: Measure) -> float | None:
    """The score itself, where every jump counts once."""
    value = float(measure(parts, np.ones((1, jumps)))[0]) if parts else np.nan
    return None if np.isnan(value) else value


def interval(values: Numbers, how: Resampling) -> Interval | None:
    """Cut the tails off. Draws without an answer are left out."""
    return cut([float(value) for value in values[~np.isnan(values)]], how)
