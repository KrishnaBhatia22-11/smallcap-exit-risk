"""How active a stock was before and during a rise. Everything is known on the day itself."""

import polars as pl

from exitrisk.config import Definitions


def median_turnover(days: int) -> pl.Expr:
    """The median daily turnover of the last `days` trading days, counting the day itself.

    Days without a trade count as 0. The result is null until the stock has enough days.
    """
    turnover = pl.when(pl.col("traded")).then(pl.col("turnover")).otherwise(0.0)
    return turnover.rolling_median(days, min_samples=days).over("stock_id")


def normal_turnover(rules: Definitions) -> pl.Expr:
    """The median turnover before the rise: day t-89 to day t-30."""
    activity = rules.activity
    return median_turnover(activity.baseline_days).shift(activity.rise_days).over("stock_id")


def activity_measures(rows: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Add normal_turnover, rise_turnover, turnover_multiple and upper_locked_days to each row.

    The rows need every trading day of a stock, with added no-trade days. The multiple is null if
    the stock is too new or if its normal turnover is 0.
    """
    rise = rules.activity.rise_days
    return (
        rows.sort("stock_id", "date")
        .with_columns(
            normal_turnover=normal_turnover(rules),
            rise_turnover=median_turnover(rise),
            upper_locked_days=pl.col("upper_locked")
            .cast(pl.Int64)
            .rolling_sum(rise, min_samples=1)
            .over("stock_id"),
        )
        .with_columns(
            turnover_multiple=pl.when(pl.col("normal_turnover") > 0).then(
                pl.col("rise_turnover") / pl.col("normal_turnover")
            )
        )
    )


def heavy_activity(rules: Definitions, multiple: float | None = None) -> pl.Expr:
    """True if turnover rose enough or the stock was often upper-locked. Null means unknown.

    `multiple` replaces the main turnover multiple in the extra reports.
    """
    wanted = rules.activity.turnover_multiple if multiple is None else multiple
    smallest = wanted - rules.numeric.comparison_tolerance
    return (pl.col("turnover_multiple") >= smallest) | (
        pl.col("upper_locked_days") >= rules.activity.upper_locked_days
    )
