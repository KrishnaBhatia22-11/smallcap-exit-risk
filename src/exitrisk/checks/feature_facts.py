"""Describe the features without looking at any outcome."""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations

import polars as pl


@dataclass(frozen=True)
class Pair:
    """How alike two features are. `first` comes first in the plan."""

    first: str
    second: str
    pearson: float | None
    spearman: float | None
    near: bool


def ranks(values: Sequence[float]) -> list[float]:
    """Places from 1. Equal values share the middle of their places."""
    return pl.Series(values, dtype=pl.Float64).rank("average").to_list()


def correlation(one: pl.Series, two: pl.Series) -> float | None:
    """Pearson correlation. None if one side never changes."""
    value = pl.select(pl.corr(one, two)).item()
    return value if value is not None and value == value else None


def near_copies(table: pl.DataFrame, names: Sequence[str], line: float) -> list[Pair]:
    """Every pair, by plain values and by ranks. Near means beyond the line in either way."""
    found = []
    for first, second in combinations(names, 2):
        both = table.select(pl.col(first, second).cast(pl.Float64)).drop_nulls()
        plain = correlation(both[first], both[second])
        by_rank = correlation(both[first].rank("average"), both[second].rank("average"))
        near = any(value is not None and abs(value) > line for value in (plain, by_rank))
        found.append(Pair(first, second, plain, by_rank, near))
    return found


def left_in_set(chosen: Sequence[str], pairs: Sequence[Pair]) -> list[str]:
    """Apply the rule of the plan: of two near-copies only the first stays in a set.

    The names must be in the order of the plan. A feature that has left cannot push out another.
    """
    near = {(pair.first, pair.second) for pair in pairs if pair.near}
    kept: list[str] = []
    for name in chosen:
        if not any((earlier, name) in near for earlier in kept):
            kept.append(name)
    return kept


def curve_distance(one: pl.Series, two: pl.Series) -> float:
    """The largest distance between the cumulative curves of two groups (Kolmogorov-Smirnov)."""
    first, second = (series.drop_nulls().cast(pl.Float64) for series in (one, two))
    points = pl.concat([first, second]).unique().sort()
    share = [
        pl.Series(group.sort().search_sorted(points, side="right"), dtype=pl.Float64) / len(group)
        for group in (first, second)
    ]
    distance = (share[0] - share[1]).abs().max()
    assert isinstance(distance, float)
    return distance


def far_out(values: pl.Series, times: float) -> int:
    """Count values more than `times` the middle half's width away from the middle half."""
    known = values.drop_nulls().cast(pl.Float64)
    low, high = known.quantile(0.25, "linear"), known.quantile(0.75, "linear")
    if low is None or high is None:
        return 0
    reach = times * (high - low)
    return int(((known < low - reach) | (known > high + reach)).sum())


def feature_line(rows: pl.DataFrame, name: str, times: float) -> dict[str, float | int | None]:
    """Range, middle, missing and far-out values of one feature."""
    values = rows[name].cast(pl.Float64)

    def point(share: float) -> float | None:
        return values.quantile(share, "linear")

    return {
        "jumps": rows.height,
        "missing": values.null_count(),
        "lowest": point(0.0),
        "low_1": point(0.01),
        "middle": point(0.5),
        "average": values.mean(),  # type: ignore[dict-item]
        "high_99": point(0.99),
        "highest": point(1.0),
        "far_out": far_out(values, times),
    }
