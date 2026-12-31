"""Decide which stocks are small on each day."""

import polars as pl

from exitrisk.config import Definitions


def small_stock_flags(panel: pl.DataFrame, rules: Definitions) -> pl.DataFrame:
    """Add the column `small`. The panel needs one row per stock and trading day, in order.

    All counts include the day itself and look only backwards. If no valid top-500 list exists on a
    day, membership is unknown and the stock is not small.
    """
    if panel["is_company"].null_count():
        raise ValueError("is_company is missing on some rows, for example on added no-trade days")
    limits = rules.small_stock
    history = pl.int_range(1, pl.len() + 1).over("stock_id")
    traded_days = (
        pl.col("traded")
        .cast(pl.Int64)
        .rolling_sum(limits.lookback_days, min_samples=1)
        .over("stock_id")
    )
    return panel.sort("stock_id", "date").with_columns(
        small=(
            pl.col("is_company")
            & ~pl.col("in_top_list").fill_null(True)
            & (history >= limits.min_history_days)
            & (traded_days >= limits.min_traded_days)
            & (pl.col("last_raw_close") >= limits.min_raw_close)
        ).fill_null(False)
    )
