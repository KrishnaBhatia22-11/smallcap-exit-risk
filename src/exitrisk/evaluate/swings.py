"""How much a stock moved from day to day before the rise. Everything is known on day t-30."""

import polars as pl

from exitrisk.config import Definitions


def add_swings(table: pl.DataFrame, rules: Definitions, least_moves: int) -> pl.DataFrame:
    """Add `swing`: the standard deviation of the daily moves over days t-89 to t-30.

    A day without a trade is a move of 0, because the adjusted close is carried forward. The swing
    is null with fewer than `least_moves` known moves.
    """
    activity = rules.activity
    close = pl.col("adj_close")
    return (
        table.select("stock_id", "day", "adj_close")
        .sort("stock_id", "day")
        .with_columns(move=close / close.shift(1).over("stock_id") - 1)
        .with_columns(
            swing=pl.col("move")
            .rolling_std(activity.baseline_days, min_samples=least_moves)
            .shift(activity.rise_days)
            .over("stock_id")
        )
        .select("stock_id", "day", "swing")
    )


def similar_swing(own: float | None, other: float | None, factor: float) -> bool:
    """True if both swings are known, above 0, and within this many times of each other."""
    if not own or not other:
        return False
    return max(own, other) / min(own, other) <= factor
