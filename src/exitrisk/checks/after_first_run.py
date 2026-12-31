"""Questions that came up only after the first real run. They change no rule and no jump.

They are kept apart, so that nobody mistakes them for checks that were planned in advance.
"""

import polars as pl

from exitrisk.checks.limits import match_rates
from exitrisk.config import Definitions
from exitrisk.ingest.download import JumpCheckSettings


def price_bands(
    moves: pl.DataFrame, rules: Definitions, settings: JumpCheckSettings
) -> pl.DataFrame:
    """The real and fake limit matches again, split finer by price."""
    edges = [0.0, *settings.price_bands]
    parts = []
    for low, high in zip(edges, [*settings.price_bands, float("inf")], strict=True):
        name = f"Rs {low:g} or more" if high == float("inf") else f"Rs {low:g} to {high:g}"
        inside = moves.filter((pl.col("close") >= low) & (pl.col("close") < high))
        parts.append(
            match_rates(inside.with_columns(band=pl.lit(name)), rules, settings.fake_levels, "band")
        )
    return pl.concat(parts)


def adjusted_inside(
    jumps: pl.DataFrame,
    table: pl.DataFrame,
    actions: pl.DataFrame,
    rules: Definitions,
    least: float,
) -> pl.DataFrame:
    """Jumps with a large price adjustment inside the 30 days, by kind of action.

    `largest one-day move` is measured after the adjustment. A wrong adjustment would show there.
    """
    factor, price = pl.col("factor"), pl.col("adj_close")
    steps = (
        table.sort("stock_id", "date")
        # A no-trade day has no factor. Without filling, a change after it would be missed.
        .with_columns(factor=pl.col("adj_factor_cumulative").forward_fill().over("stock_id"))
        .with_columns(
            change=(factor / factor.shift(1).over("stock_id") - 1).abs(),
            move=(price / price.shift(1).over("stock_id") - 1).abs(),
        )
        .filter(pl.col("change") > least)
        .select("stock_id", "date", "change", "move", step_day="day")
    )
    kinds = (
        actions.filter(pl.col("effective_date").is_not_null())
        .group_by("stock_id", date="effective_date")
        .agg(pl.col("type").unique().sort().str.join(" and ").alias("kind"))
    )
    inside = (
        jumps.select("stock_id", "day", "has_problem")
        .join(steps, on="stock_id")
        .filter(
            (pl.col("step_day") > pl.col("day") - rules.jump.return_days)
            & (pl.col("step_day") <= pl.col("day"))
        )
        .join(kinds, on=["stock_id", "date"], how="left")
        .with_columns(pl.col("kind").fill_null("no action in the data"))
    )
    return (
        inside.group_by("kind")
        .agg(
            pl.struct("stock_id", "day").n_unique().cast(pl.Int64).alias("jumps"),
            pl.struct("stock_id", "day")
            .filter(pl.col("has_problem"))
            .n_unique()
            .cast(pl.Int64)
            .alias("already marked as a problem"),
            pl.col("move").max().alias("largest one-day move"),
        )
        .sort(["jumps", "kind"], descending=[True, False])
    )


def sure_locked_jumps(
    jumps: pl.DataFrame, table: pl.DataFrame, rules: Definitions
) -> tuple[int, int, dict[str, int]]:
    """Count jumps with enough upper-locked days, and how much rests on doubtful ones.

    Given are all such jumps, those that keep enough locked days without the days under Rs 10, and
    those that count as heavy only because of locked days under Rs 10, by group for trapped results.
    """
    days, need = rules.jump.return_days, rules.activity.upper_locked_days
    sure = (pl.col("upper_locked") & ~pl.col("locked_low_confidence")).cast(pl.Int64)
    counted = (
        table.sort("stock_id", "date")
        .with_columns(sure=sure.rolling_sum(days, min_samples=1).over("stock_id"))
        .select("stock_id", "day", "sure")
    )
    locked = jumps.filter(pl.col("heavy_by_locked_days")).join(counted, on=["stock_id", "day"])
    enough = pl.col("sure") >= need
    level = rules.activity.turnover_multiple - rules.numeric.comparison_tolerance
    busy = (pl.col("turnover_multiple") >= level).fill_null(False)
    only = locked.filter(~enough & ~busy).group_by("result_group").len().sort("result_group")
    return locked.height, locked.filter(enough).height, dict(only.iter_rows())


def started_cheap(jumps: pl.DataFrame, table: pl.DataFrame, rules: Definitions) -> int:
    """Count main jumps whose last raw close on day t-30 was under the price line of the rules."""
    start = (
        table.sort("stock_id", "date")
        .with_columns(first=pl.col("last_raw_close").shift(rules.jump.return_days).over("stock_id"))
        .select("stock_id", "day", "first")
    )
    main = jumps.filter(pl.col("result_group") == "main").join(start, on=["stock_id", "day"])
    return main.filter(pl.col("first") < rules.periods.trapped_main_min_raw_close).height
