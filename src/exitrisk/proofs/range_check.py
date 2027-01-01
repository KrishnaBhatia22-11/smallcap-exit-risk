"""Try the 95% ranges on made-up jumps whose true difference is known. No real data is used."""

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import sqrt

from exitrisk.evaluate.resample import Resampling, interval_of_sums
from exitrisk.ingest.download import RangeCheckSettings

MATCHES = 5
NORMAL_95 = 1.96
SMALLEST, LARGEST, MIDDLE, SPREAD = 8, 250, 60, 0.7  # Jumps in a made-up quarter.


@dataclass(frozen=True)
class Case:
    """One kind of made-up history, with its true difference."""

    name: str
    truth: float
    chances: Callable[[random.Random, int], list[tuple[float, float, float]]]


@dataclass(frozen=True)
class RangeResult:
    """How often the range held the truth, by quarter and if single jumps were used instead."""

    name: str
    truth: float
    held: float
    held_by_single_jumps: float
    above_zero: float


def calm(source: random.Random, quarters: int) -> list[tuple[float, float, float]]:
    """Every quarter has the same chances: 12% for jumps and 5% for matches."""
    return [(0.12, 0.05, 1.0)] * quarters


def waves(source: random.Random, quarters: int) -> list[tuple[float, float, float]]:
    """Good and bad quarters. They move jumps more than matches."""
    shocks = [source.uniform(-1, 1) for _ in range(quarters)]
    return [(0.12 + 0.10 * s, 0.05 + 0.04 * s, 1.0) for s in shocks]


def long_waves(source: random.Random, quarters: int) -> list[tuple[float, float, float]]:
    """Waves that reach into the next quarter, and bring up to half as many jumps again."""
    shocks = [source.uniform(-1, 1) for _ in range(quarters + 1)]
    mixed = [(a + b) / 2 for a, b in pairwise(shocks)]
    return [(0.12 + 0.10 * s, 0.05 + 0.04 * s, 1 + 0.5 * s) for s in mixed]


def nothing(source: random.Random, quarters: int) -> list[tuple[float, float, float]]:
    """No true difference, but jumps and matches have their own good and bad quarters."""
    return [
        (0.08 + 0.06 * source.uniform(-1, 1), 0.08 + 0.06 * source.uniform(-1, 1), 1.0)
        for _ in range(quarters)
    ]


# In the long waves the truth is larger than 7 points, because bad quarters have more jumps. The
# mean of two even draws has a variance of 1/6, so the extra is 0.06 * 0.5 / 6.
CASES = [
    Case("calm", 0.07, calm),
    Case("waves inside quarters", 0.07, waves),
    Case("waves that cross quarters and bring more jumps", 0.07 + 0.06 * 0.5 / 6, long_waves),
    Case("no true difference, with waves", 0.0, nothing),
]


def made_up_quarters(
    case: Case, source: random.Random, quarters: int
) -> list[tuple[int, int, float]]:
    """Jumps, bad jumps and the summed averages of their matches, for each quarter."""
    rows = []
    for jump_chance, match_chance, busy in case.chances(source, quarters):
        size = min(LARGEST, max(SMALLEST, MIDDLE * source.lognormvariate(0, SPREAD)))
        count = max(1, round(size * busy))
        bad = source.binomialvariate(count, jump_chance)
        others = source.binomialvariate(count * MATCHES, match_chance) / MATCHES
        rows.append((count, bad, others))
    return rows


def difference(sums: Sequence[float]) -> float:
    """The difference of the two rates from the summed columns."""
    return (sums[1] - sums[-1]) / sums[0]


def single_jump_range(rows: list[tuple[int, int, float]]) -> tuple[float, float]:
    """The textbook range that treats each jump as separate evidence."""
    count, bad, others = (sum(row[place] for row in rows) for place in range(3))
    own, other = bad / count, others / count
    spread = sqrt((own * (1 - own) + other * (1 - other) / MATCHES) / count)
    return own - other - NORMAL_95 * spread, own - other + NORMAL_95 * spread


def check_ranges(settings: RangeCheckSettings, tail: float, seed: int) -> list[RangeResult]:
    """Count how often the range of each made-up history holds the truth."""
    results = []
    for number, case in enumerate(CASES):
        source = random.Random(seed + number)
        held = single = above = 0
        for world in range(settings.worlds):
            rows = made_up_quarters(case, source, settings.quarters)
            how = Resampling(settings.resamples, tail, seed + world)
            span = interval_of_sums(
                [(f"{place:04}", row) for place, row in enumerate(rows)], difference, how
            )
            assert span is not None
            low, high = single_jump_range(rows)
            held += span.low <= case.truth <= span.high
            single += low <= case.truth <= high
            above += span.low > 0
        worlds = settings.worlds
        results.append(
            RangeResult(case.name, case.truth, held / worlds, single / worlds, above / worlds)
        )
    return results
