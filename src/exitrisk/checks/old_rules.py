"""Work out the jump lists of rules 1.0.0 and 1.1.0-rc1 again, to compare them with the current one.

Version 1.0.0 took the middle one-day return of each day and linked 30 of them. That line drifts
downward. Version 1.1.0-rc1 has the market line of today. Both looked at the excess return only, and
not at the stock's own return. The old rules live only here, so that the difference between the
versions can be counted. They must never be used for a result.

The lists are compared on the same stock and the same day only. To ask if an old jump has a new jump
some days later, or fell into the wait after a new one, would use prices after a jump day. So nobody
may ask that here.
"""

import hashlib
from dataclasses import dataclass
from itertools import pairwise

import polars as pl

from exitrisk.checks.evidence import by_year
from exitrisk.config import Definitions
from exitrisk.jumps.detect import jumps_in
from exitrisk.jumps.periods import jump_period

LIST_LAG = 1  # Version 1.0.0 used the small-stock list of the day before.
KEYS = ["stock_id", "day"]


@dataclass(frozen=True)
class SavedRun:
    """What the first run of an old version left behind.

    `counts` holds jumps and stocks per year, and `mark` the fingerprint of its train and
    tune jumps.
    """

    name: str
    counts: pl.DataFrame
    mark: str


@dataclass(frozen=True)
class Change:
    """Two versions next to each other, on the same stock and day."""

    earlier: str
    later: str
    stayed: int
    left: int
    joined: int


@dataclass(frozen=True)
class VersionComparison:
    """All versions side by side. Train and tune only, apart from `test`, which has counts.

    `left_for_own_rise` counts the jumps of the version before that rose less than the new line
    themselves.
    """

    names: list[str]
    totals: pl.DataFrame
    years: pl.DataFrame
    test: pl.DataFrame
    changes: list[Change]
    left_for_own_rise: int
    days: int
    old_market: float
    new_market: float
    old_lower: float
    same_as_first_run: dict[str, bool]


def old_market(table: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """The market return of version 1.0.0: 30 daily medians, linked. `table` needs `small`."""
    days = rules.jump.return_days
    daily = (
        table.sort("stock_id", "date")
        .with_columns(
            one_day=pl.col("adj_close") / pl.col("adj_close").shift(1).over("stock_id") - 1,
            counts=pl.col("small").shift(LIST_LAG).over("stock_id")
            & pl.col("traded")
            & pl.col("traded").shift(1).over("stock_id"),
        )
        .filter(pl.col("counts"))
        .group_by("day")
        .agg(pl.col("one_day").median(), pl.len().alias("stocks"))
        .with_columns(
            one_day=pl.when(pl.col("stocks") >= rules.market_return.min_stocks).then("one_day")
        )
    )
    return (
        table.select(pl.col("day").unique().sort())
        .join(daily, on="day", how="left", maintain_order="left")
        .select(
            "day",
            old_market=pl.col("one_day").log1p().rolling_sum(days, min_samples=days).exp() - 1,
        )
    )


def without_own_test(rules: Definitions) -> Definitions:
    """The rules as they were before a jump needed a high return of its own."""
    jump = rules.jump.model_copy(update={"own_threshold": float("-inf")})
    return rules.model_copy(update={"jump": jump})


def old_jumps(table: pl.DataFrame, periods: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """The usable jumps of an old version, by the excess return in the table."""
    found = jumps_in(table, without_own_test(rules), rules.jump.excess_threshold)
    placed = [jump_period(day, periods) for day in found["day"].to_list()]
    return (
        found.with_columns(
            pl.Series("period", [name for name, _ in placed], dtype=pl.String),
            pl.Series("usable", [usable for _, usable in placed], dtype=pl.Boolean),
        )
        .filter("usable")
        .select(*KEYS, "date", "period")
        .join(table.select(*KEYS, "stock_return"), on=KEYS)
    )


def old_lists(
    table: pl.DataFrame, periods: pl.DataFrame, rules: Definitions
) -> dict[str, pl.DataFrame]:
    """The lists of the old versions, oldest first."""
    first = (
        table.join(old_market(table, rules), on="day", how="left")
        .with_columns(excess_return=pl.col("stock_return") - pl.col("old_market"))
        .sort("stock_id", "date")
    )
    return {
        "1.0.0": old_jumps(first, periods, rules),
        "1.1.0-rc1": old_jumps(table, periods, rules),
    }


def rose_little(rules: Definitions) -> pl.Expr:
    """True if the stock itself rose less than a jump needs."""
    return pl.col("stock_return") < rules.jump.own_threshold - rules.numeric.comparison_tolerance


def totals_table(lists: dict[str, pl.DataFrame], rules: Definitions) -> pl.DataFrame:
    """Counts of every list for train, tune and both together."""
    rows = []
    for name, group in (
        ("train", pl.col("period") == "train"),
        ("tune", pl.col("period") == "tune"),
        ("train and tune", pl.lit(True)),
    ):
        row: dict[str, object] = {"period": name}
        for label, jumps in lists.items():
            some = jumps.filter(group)
            low = f"{label}: own rise under {rules.jump.own_threshold:.0%}"
            row[f"{label} jumps"] = some.height
            row[f"{label} stocks"] = some["stock_id"].n_unique()
            row[low] = some.filter(rose_little(rules)).height
        rows.append(row)
    return pl.DataFrame(rows)


def fingerprint(jumps: pl.DataFrame) -> str:
    """One checksum for a list of jumps. It changes if any stock or date changes."""
    rows = sorted(f"{stock},{day}" for stock, day in jumps["stock_id", "date"].iter_rows())
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def side_by_side(counts: dict[str, pl.DataFrame], keys: list[str]) -> pl.DataFrame:
    """Join yearly counts of several versions. A year without a jump gets 0."""
    joined: pl.DataFrame | None = None
    for name, table in counts.items():
        renamed = table.select(
            *keys, pl.col("jumps").alias(f"{name} jumps"), pl.col("stocks").alias(f"{name} stocks")
        )
        joined = (
            renamed
            if joined is None
            else joined.join(renamed, on=keys, how="full", coalesce=True, maintain_order="left")
        )
    assert joined is not None
    return joined.with_columns(pl.exclude(keys).fill_null(0)).sort("year")


def compare_versions(
    table: pl.DataFrame,
    new: pl.DataFrame,
    periods: pl.DataFrame,
    test: pl.DataFrame,
    saved: list[SavedRun],
    current: str,
    rules: Definitions,
) -> VersionComparison:
    """Count what changed from version to version. `current` is the name of the current rules."""
    before = old_lists(table, periods, rules)
    if [run.name for run in saved] != list(before):
        raise ValueError(f"the first runs of {list(before)} are needed, in this order")
    lists = {**before, current: new}
    changes = []
    for (earlier, some), (later, others) in pairwise(lists.items()):
        stayed = some.join(others, on=KEYS, how="semi").height
        changes.append(Change(earlier, later, stayed, some.height - stayed, others.height - stayed))
    line = (
        table.select("day", "market_period_return")
        .unique()
        .join(old_market(table, rules), on="day")
        .drop_nulls()
    )
    means = line.select(
        old=pl.col("old_market").mean(),
        new=pl.col("market_period_return").mean(),
        lower=(pl.col("old_market") < pl.col("market_period_return")).mean(),
    ).row(0, named=True)
    is_test = pl.col("period") == "test"
    counts = {
        run.name: run.counts.with_columns(pl.col("year").cast(pl.Int32)).sort("year")
        for run in saved
    }
    return VersionComparison(
        names=list(lists),
        totals=totals_table(lists, rules),
        years=side_by_side(
            {name: by_year(jumps) for name, jumps in lists.items()}, ["period", "year"]
        ),
        test=side_by_side(
            {**{name: some.filter(is_test) for name, some in counts.items()}, current: test},
            ["year"],
        ),
        changes=changes,
        left_for_own_rise=list(before.values())[-1].filter(rose_little(rules)).height,
        days=line.height,
        old_market=means["old"],
        new_market=means["new"],
        old_lower=means["lower"],
        same_as_first_run={
            run.name: counts[run.name].filter(~is_test).equals(by_year(before[run.name]))
            and fingerprint(before[run.name]) == run.mark
            for run in saved
        },
    )
