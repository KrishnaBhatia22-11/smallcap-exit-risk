"""Ranges for a result, found by drawing whole groups of jumps again and again.

Jumps come in waves, so single jumps are not separate pieces of evidence. Whole quarters, months or
stocks are drawn with replacement, as many as there are, and the result is worked out each time.
"""

import random
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from statistics import mean


@dataclass(frozen=True)
class Resampling:
    """How often to draw, how much to cut off on each side, and the seed."""

    draws: int
    tail: float
    seed: int


@dataclass(frozen=True)
class Interval:
    """The lower and the upper end of a range."""

    low: float
    high: float


Statistic = Callable[[Sequence[float]], float | None]


def point(ordered: Sequence[float], share: float) -> float:
    """The value below which this share of the ordered values lies, with a line between two."""
    position = share * (len(ordered) - 1)
    below = int(position)
    above = min(below + 1, len(ordered) - 1)
    return ordered[below] + (ordered[above] - ordered[below]) * (position - below)


def cut(values: list[float], how: Resampling) -> Interval | None:
    """Cut the tails off. None if nothing could be worked out."""
    if not values:
        return None
    ordered = sorted(values)
    return Interval(point(ordered, how.tail), point(ordered, 1 - how.tail))


def interval_of_sums(
    rows: Iterable[tuple[str, Sequence[float]]], statistic: Statistic, how: Resampling
) -> Interval | None:
    """The range of a result that needs only sums, such as a rate or a difference of rates.

    Each row is a group name and the numbers to add up. None with fewer than two groups.
    """
    totals: dict[str, list[float]] = {}
    for group, numbers in rows:
        if group in totals:
            totals[group] = [a + b for a, b in zip(totals[group], numbers, strict=True)]
        else:
            totals[group] = list(numbers)
    if len(totals) <= 1:
        return None
    groups = [totals[name] for name in sorted(totals)]
    source, results = random.Random(how.seed), list[float]()
    for _ in range(how.draws):
        drawn = source.choices(groups, k=len(groups))
        result = statistic([sum(column) for column in zip(*drawn, strict=True)])
        if result is not None:
            results.append(result)
    return cut(results, how)


def interval_two_ways(
    rows: Iterable[tuple[str, str, Sequence[float]]], statistic: Statistic, how: Resampling
) -> Interval | None:
    """The range if whole quarters **and** whole stocks are drawn, each with replacement.

    Each row is a quarter, a stock and the numbers to add up. It counts as often as its quarter was
    drawn times as often as its stock was drawn. None with fewer than two of either.
    """
    cells: dict[str, dict[str, list[float]]] = defaultdict(dict)
    stocks = set[str]()
    for quarter, stock, numbers in rows:
        stocks.add(stock)
        held = cells[quarter].get(stock, [0.0] * len(numbers))
        cells[quarter][stock] = [a + b for a, b in zip(held, numbers, strict=True)]
    if len(cells) <= 1 or len(stocks) <= 1:
        return None
    first, second = sorted(cells), sorted(stocks)
    source, results = random.Random(how.seed), list[float]()
    for _ in range(how.draws):
        quarters = source.choices(first, k=len(first))
        times = Counter(source.choices(second, k=len(second)))
        drawn = [
            [times[stock] * number for number in numbers]
            for quarter in quarters
            for stock, numbers in cells[quarter].items()
            if times[stock]
        ]
        if drawn:
            result = statistic([sum(column) for column in zip(*drawn, strict=True)])
            if result is not None:
                results.append(result)
    return cut(results, how)


def weighted_median(rows: Iterable[tuple[float, float]]) -> float | None:
    """The middle value, where each value counts with its weight.

    It is the first value at which at least half of the weight is reached. If exactly half is
    reached, it is the middle between that value and the next one.
    """
    ordered = sorted((value, weight) for value, weight in rows if weight > 0)
    return _middle(ordered, sum(weight for _, weight in ordered))


def _middle(ordered: Sequence[tuple[float, float]], total: float) -> float | None:
    """The weighted median of rows that are in order already and have a weight above 0."""
    left, right = 0.0, total
    for place, (value, weight) in enumerate(ordered):
        left += weight
        right -= weight
        if left > right:
            return value
        if left == right and place + 1 < len(ordered):
            return mean((value, ordered[place + 1][0]))
    return ordered[-1][0] if ordered else None


def interval_of_median(
    rows: Iterable[tuple[str, float, float]], how: Resampling
) -> Interval | None:
    """The range of a weighted median. Each row is a group name, a value and a weight."""
    ordered = sorted((value, weight, group) for group, value, weight in rows if weight > 0)
    groups = sorted({group for _, _, group in ordered})
    if len(groups) <= 1:
        return None
    weights: dict[str, float] = defaultdict(float)
    for _, weight, group in ordered:
        weights[group] += weight
    source, results = random.Random(how.seed), list[float]()
    for _ in range(how.draws):
        times = Counter(source.choices(groups, k=len(groups)))
        total = sum(weights[group] * count for group, count in times.items())
        drawn = ((value, weight * times[group]) for value, weight, group in ordered if times[group])
        reached = 0.0
        for value, weight in drawn:
            reached += weight
            if reached + reached >= total:
                results.append(value)
                break
    return cut(results, how)
