"""Work out the jump list of rules version 1.0.0 again, and compare it with the current list.

Version 1.0.0 took the middle one-day return of each day and linked 30 of them. That line drifts
downward. The old rule lives only here, so that the difference between the versions can be counted.
It must never be used for a result.

The two lists are compared on the same stock and the same day only. To ask if an old jump has a new
jump some days later, or fell into the wait after a new one, would use prices after a jump day. So
nobody may ask that here.
"""

import hashlib
from dataclasses import dataclass

import polars as pl

from exitrisk.checks.evidence import by_year
from exitrisk.config import Definitions
from exitrisk.jumps.detect import jumps_in
from exitrisk.jumps.periods import jump_period

LIST_LAG = 1  # Version 1.0.0 used the small-stock list of the day before.
KEYS = ["stock_id", "day"]


@dataclass(frozen=True)
class OldAgainstNew:
    """The two versions side by side. Train and tune only, apart from `test`, which has counts."""

    totals: pl.DataFrame
    years: pl.DataFrame
    test: pl.DataFrame
    stayed: int
    left: int
    joined: int
    days: int
    old_market: float
    new_market: float
    old_lower: float
    same_as_first_run: bool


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


def old_jumps(table: pl.DataFrame, periods: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """The usable jumps of version 1.0.0, with period, date and the stock's own return."""
    old = (
        table.join(old_market(table, rules), on="day", how="left")
        .with_columns(excess_return=pl.col("stock_return") - pl.col("old_market"))
        .sort("stock_id", "date")
    )
    found = jumps_in(old, rules, rules.jump.excess_threshold)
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


def totals_table(old: pl.DataFrame, new: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Counts of both lists for train, tune and both together."""
    limit = rules.jump.excess_threshold - rules.numeric.comparison_tolerance
    rows = []
    for name, group in (
        ("train", pl.col("period") == "train"),
        ("tune", pl.col("period") == "tune"),
        ("train and tune", pl.lit(True)),
    ):
        row: dict[str, object] = {"period": name}
        for label, jumps in (("old", old), ("new", new)):
            some = jumps.filter(group)
            row[f"{label} jumps"] = some.height
            row[f"{label} stocks"] = some["stock_id"].n_unique()
            low = some.filter(pl.col("stock_return") < limit).height
            row[f"{label}: own rise under {rules.jump.excess_threshold:.0%}"] = low
        rows.append(row)
    return pl.DataFrame(rows)


def fingerprint(jumps: pl.DataFrame) -> str:
    """One checksum for a list of jumps. It changes if any stock or date changes."""
    rows = sorted(f"{stock},{day}" for stock, day in jumps["stock_id", "date"].iter_rows())
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def compare_versions(
    table: pl.DataFrame,
    new: pl.DataFrame,
    periods: pl.DataFrame,
    test: pl.DataFrame,
    first_run_counts: pl.DataFrame,
    first_run_list: str,
    rules: Definitions,
) -> OldAgainstNew:
    """Count what changed.

    `first_run_counts` holds the yearly counts of the first run, and `first_run_list` the
    fingerprint of its train and tune jumps.
    """
    old = old_jumps(table, periods, rules)
    stayed = old.join(new, on=KEYS, how="semi")
    years = (
        by_year(old)
        .rename({"jumps": "old jumps", "stocks": "old stocks"})
        .join(
            by_year(new).rename({"jumps": "new jumps", "stocks": "new stocks"}),
            on=["period", "year"],
            how="full",
            coalesce=True,
        )
        .join(
            by_year(stayed).select("period", "year", stayed="jumps"),
            on=["period", "year"],
            how="left",
        )
        .with_columns(pl.exclude("period", "year").fill_null(0))
        .with_columns(
            left=pl.col("old jumps") - pl.col("stayed"),
            joined=pl.col("new jumps") - pl.col("stayed"),
        )
        .sort("year")
    )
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
    saved = first_run_counts.with_columns(pl.col("year").cast(pl.Int32)).sort("year")
    is_test = pl.col("period") == "test"
    return OldAgainstNew(
        totals=totals_table(old, new, rules),
        years=years,
        test=saved.filter(is_test)
        .select("year", pl.col("jumps").alias("old jumps"), pl.col("stocks").alias("old stocks"))
        .join(test.select("year", "jumps", "stocks"), on="year", how="full", coalesce=True)
        .rename({"jumps": "new jumps", "stocks": "new stocks"})
        .sort("year"),
        stayed=stayed.height,
        left=old.height - stayed.height,
        joined=new.height - stayed.height,
        days=line.height,
        old_market=means["old"],
        new_market=means["new"],
        old_lower=means["lower"],
        same_as_first_run=saved.filter(~is_test).equals(by_year(old))
        and fingerprint(old) == first_run_list,
    )
