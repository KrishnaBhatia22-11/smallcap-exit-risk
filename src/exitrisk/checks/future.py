"""Cut the real data after a day, work everything out again, and see if any answer changes.

This cannot test values that the source itself filled in later: the publisher's adjustment factors,
its top-500 lists, and corrected prices. They already sit in the rows before the cut.
"""

import random
from collections.abc import Callable
from dataclasses import dataclass

import polars as pl

from exitrisk.config import Definitions
from exitrisk.jumps.build import OpenResult, measure
from exitrisk.jumps.comparison import find_matches
from exitrisk.jumps.detect import jumps_in
from exitrisk.jumps.problems import add_problems

NUMBERS = [
    "stock_return",
    "market_period_return",
    "excess_return",
    "turnover_multiple",
    "normal_turnover",
    "rise_turnover",
]
FACTS = [
    "small",
    "eligible",
    "limit_level",
    "upper_locked",
    "lower_locked",
    "upper_locked_days",
    "sure_locked_days",
    "late",
    "start_date",
]


@dataclass(frozen=True)
class FutureTest:
    """The result of cutting the data after each sampled day."""

    jump_days: int
    ordinary_days: int
    cuts: int
    changed: list[tuple[str, int]]
    largest_gap: float


def cut_after(rows: pl.DataFrame, day: int) -> pl.DataFrame:
    """Make the panel that a person would have had on this day.

    Added no-trade rows after a stock's last trade are removed too: on the day itself nobody could
    know that the stock would trade again.
    """
    past = rows.filter(pl.col("day") <= day)
    last_trade = pl.col("day").filter(pl.col("traded")).max().over("stock_id")
    return past.filter(pl.col("day") <= last_trade)


def sample_days(result: OpenResult, wanted: int, seed: int) -> pl.DataFrame:
    """Pick jumps, and ordinary days on which a stock could have jumped but did not."""
    source = random.Random(seed)
    keys = ["stock_id", "day"]
    jumps = result.jumps.select(keys).sort(keys)
    ordinary = (
        result.table.filter(
            pl.col("eligible") & pl.col("traded") & pl.col("excess_return").is_not_null()
        )
        .select(keys)
        .join(result.every_jump.select(keys), on=keys, how="anti")
        .sort(keys)
    )
    picked = [
        rows[sorted(source.sample(range(rows.height), min(wanted, rows.height)))]
        for rows in (jumps, ordinary)
    ]
    return pl.concat(
        [
            picked[0].with_columns(is_jump=pl.lit(True)),
            picked[1].with_columns(is_jump=pl.lit(False)),
        ]
    ).sort("day", "stock_id")


def answers(
    table: pl.DataFrame,
    found: pl.DataFrame,
    events: pl.DataFrame,
    wanted: pl.DataFrame,
    rules: Definitions,
) -> pl.DataFrame:
    """Everything we say about each wanted stock and day, one row each."""
    keys = ["stock_id", "day"]
    matches = (
        find_matches(table, found, rules, rules.jump.excess_threshold)
        .join(wanted.select(keys), on=keys, how="semi")
        .sort(*keys, "rank")
        .group_by(keys, maintain_order=True)
        .agg(pl.col("match_id").str.join(" ").alias("matched_with"))
    )
    rows = (
        wanted.select(keys)
        .join(table, on=keys, how="left", maintain_order="left")
        .select(*keys, *FACTS, *NUMBERS)
        .join(found.select(*keys, jump=pl.lit(True)), on=keys, how="left", maintain_order="left")
        .join(matches, on=keys, how="left", maintain_order="left")
        .with_columns(pl.col("jump").fill_null(False))
    )
    return add_problems(rows, events, rules).sort(keys)


def differences(
    now: pl.DataFrame, before: pl.DataFrame, tolerance: float
) -> tuple[list[tuple[str, int]], float]:
    """List the stock-days with any different answer, and the largest gap between two numbers."""
    changed: set[tuple[str, int]] = set()
    largest = 0.0
    for new, old in zip(now.iter_rows(named=True), before.iter_rows(named=True), strict=True):
        for name, value in new.items():
            other = old[name]
            if name in NUMBERS and value is not None and other is not None:
                gap = abs(value - other) / max(1.0, abs(other))
                largest = max(largest, gap)
                same = gap <= tolerance
            else:
                same = value == other
            if not same:
                changed.add((new["stock_id"], new["day"]))
    return sorted(changed), largest


def future_test(
    panel: pl.DataFrame,
    events: pl.DataFrame,
    result: OpenResult,
    rules: Definitions,
    wanted: int,
    seed: int,
    progress: Callable[[str], None] = lambda _: None,
) -> FutureTest:
    """Recalculate each sampled stock-day from a panel that ends on that day."""
    picked = sample_days(result, wanted, seed)
    found = result.every_jump.select("stock_id", "date", "day", "excess_return")
    full = answers(result.table, found, events, picked, rules)
    changed: list[tuple[str, int]] = []
    largest = 0.0
    days = picked["day"].unique().sort().to_list()
    for number, day in enumerate(days, start=1):
        table = measure(cut_after(panel, day), rules)
        again = jumps_in(table, rules, rules.jump.excess_threshold)
        today = picked.filter(pl.col("day") == day)
        new = answers(table, again, events.filter(pl.col("day") <= day), today, rules)
        old = full.filter(pl.col("day") == day)
        different, gap = differences(new, old, rules.numeric.comparison_tolerance)
        changed += different
        largest = max(largest, gap)
        if number % 50 == 0 or number == len(days):
            progress(f"future test: {number} of {len(days)} cuts, {len(changed)} changed")
    jumps = int(picked["is_jump"].sum())
    return FutureTest(
        jump_days=jumps,
        ordinary_days=picked.height - jumps,
        cuts=len(days),
        changed=changed,
        largest_gap=largest,
    )
