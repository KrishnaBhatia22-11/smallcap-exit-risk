"""Measure how well an order of risk finds the bad endings, year by year.

A row is a year, a level of risk (higher is riskier) and whether it ended badly. Jumps of different
years are never put in one order, because each year has its own learned rule.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from statistics import mean

Row = tuple[int, float, bool]
Level = tuple[int, int]  # Jumps, and how many of them ended badly.
Years = Mapping[int, Mapping[float, Level]]


def by_level(rows: Iterable[Row]) -> dict[int, dict[float, Level]]:
    """Count jumps and bad endings for each year and level."""
    found: dict[int, dict[float, Level]] = defaultdict(dict)
    for year, level, bad in rows:
        jumps, endings = found[year].get(level, (0, 0))
        found[year][level] = (jumps + 1, endings + bad)
    return dict(found)


def found_at_the_top(levels: Mapping[float, Level], share: float) -> float:
    """Bad endings among the riskiest `share` of one year. Ties across the line are split fairly."""
    left = share * sum(jumps for jumps, _ in levels.values())
    found = 0.0
    for level in sorted(levels, reverse=True):
        jumps, bad = levels[level]
        if jumps >= left:
            return found + bad * left / jumps
        found, left = found + bad, left - jumps
    return found


def main_score(years: Years, share: float) -> float | None:
    """The share of all bad endings found among the riskiest `share` of jumps of each year."""
    bad = sum(count for levels in years.values() for _, count in levels.values())
    if not bad:
        return None
    return sum(found_at_the_top(levels, share) for levels in years.values() if levels) / bad


def auc(years: Years) -> float | None:
    """The chance that a bad jump stands above a good one of the same year. Ties count half."""
    right = pairs = 0.0
    for levels in years.values():
        good_below = 0
        good = sum(jumps - bad for jumps, bad in levels.values())
        for level in sorted(levels):
            jumps, bad = levels[level]
            right += bad * mean((good_below, good_below + jumps - bad))  # Ties count half.
            pairs += bad * good
            good_below += jumps - bad
    return right / pairs if pairs else None


def average_precision(years: Years) -> float | None:
    """Precision at each level of risk, weighted by the bad endings that the level adds."""
    total = weight = 0.0
    for levels in years.values():
        jumps = bad = 0
        for level in sorted(levels, reverse=True):
            more, worse = levels[level]
            jumps, bad = jumps + more, bad + worse
            total += worse * bad / jumps
            weight += worse
    return total / weight if weight else None


def add_up(parts: Sequence[Years]) -> dict[int, dict[float, Level]]:
    """Put several sets of counts together. A set that comes twice counts twice."""
    found: dict[int, dict[float, Level]] = defaultdict(dict)
    for part in parts:
        for year, levels in part.items():
            held = found[year]
            for level, (jumps, bad) in levels.items():
                old = held.get(level, (0, 0))
                held[level] = (old[0] + jumps, old[1] + bad)
    return dict(found)
